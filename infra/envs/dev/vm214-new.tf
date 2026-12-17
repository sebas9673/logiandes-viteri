# Variante para reconstrucción sobre un destino donde el ID 214 esté libre.
# Mantener null en el laboratorio existente y en el plan de importación.
variable "vm214_new" {
  description = "Parámetros explícitos de VM 214 para una reconstrucción nueva y autorizada."
  type = object({
    node_name         = string
    image_id          = string
    disk_datastore    = string
    disk_size         = number
    cloudinit_storage = string
    cpu_type          = string
    cores             = number
    public_cidr       = string
    public_gateway    = string
    data_cidr         = string
    start             = optional(bool, false)
  })
  default = null

  validation {
    condition = var.vm214_new == null ? true : (
      var.vm214 == null &&
      can(regex("^[^:]+:import/[^/]+$", var.vm214_new.image_id)) &&
      can(cidrhost(var.vm214_new.public_cidr, 0)) &&
      can(cidrhost(var.vm214_new.data_cidr, 0)) &&
      var.vm214_new.cores >= 1 && var.vm214_new.disk_size >= 8
    )
    error_message = "La creación de VM 214 requiere una imagen import aprobada, CIDR válido y que vm214 sea null."
  }
}

resource "proxmox_virtual_environment_vm" "k3s_new" {
  for_each = var.vm214_new == null ? {} : { fresh = var.vm214_new }

  node_name     = each.value.node_name
  vm_id         = 214
  name          = "logi-k8s"
  started       = each.value.start
  on_boot       = false
  boot_order    = ["scsi0"]
  scsi_hardware = "virtio-scsi-single"

  lifecycle {
    prevent_destroy = true
  }

  cpu {
    cores = each.value.cores
    type  = each.value.cpu_type
  }

  memory {
    dedicated = 4096
  }

  disk {
    datastore_id = each.value.disk_datastore
    size         = each.value.disk_size
    import_from  = each.value.image_id
    interface    = "scsi0"
  }

  network_device {
    bridge   = "vmbr0"
    model    = "virtio"
    firewall = true
  }

  network_device {
    bridge   = "vmbr21"
    model    = "virtio"
    firewall = true
  }

  initialization {
    datastore_id = each.value.cloudinit_storage
    ip_config {
      ipv4 {
        address = each.value.public_cidr
        gateway = each.value.public_gateway
      }
    }
    ip_config {
      ipv4 {
        address = each.value.data_cidr
      }
    }
    user_account {
      username = "ubuntu"
      keys     = [trimspace(file(pathexpand(var.ssh_public_key_file)))]
    }
  }

  operating_system {
    type = "l26"
  }
}
