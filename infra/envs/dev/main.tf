terraform {
  required_version = ">= 1.13.0, < 2.0.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.124.0"
    }
  }
}

provider "proxmox" {}

data "proxmox_file" "ubuntu" {
  count        = var.bootstrap_image == null ? 1 : 0
  node_name    = "pve"
  datastore_id = "local"
  content_type = "import"
  file_name    = "ubuntu-24.04-server-cloudimg-amd64.img.raw"
}

resource "proxmox_download_file" "ubuntu" {
  count = var.bootstrap_image == null ? 0 : 1

  node_name           = "pve"
  datastore_id        = "local"
  content_type        = "import"
  url                 = var.bootstrap_image.url
  checksum            = var.bootstrap_image.sha256
  checksum_algorithm  = "sha256"
  file_name           = "logiandes-noble-${substr(var.bootstrap_image.sha256, 0, 16)}.qcow2"
  overwrite           = false
  overwrite_unmanaged = false
}

locals {
  ubuntu_image_id = var.bootstrap_image == null ? data.proxmox_file.ubuntu[0].id : proxmox_download_file.ubuntu[0].id
}

output "ubuntu_image_id" {
  value = local.ubuntu_image_id
}
module "network" {
  source        = "../../modules/network"
  node_name     = "pve"
  public_bridge = "vmbr0"

  private_networks = {
    app_a = {
      bridge = "vmbr11"
      cidr   = "10.0.11.0/24"
    }
    app_b = {
      bridge = "vmbr12"
      cidr   = "10.0.12.0/24"
    }
    data = {
      bridge = "vmbr21"
      cidr   = "10.0.21.0/24"
    }
  }
}

module "compute" {
  source         = "../../modules/compute"
  node_name      = "pve"
  image_id       = local.ubuntu_image_id
  ssh_public_key = trimspace(file(pathexpand(var.ssh_public_key_file)))
  start_vms      = var.start_vms
  start_on_boot  = var.bootstrap_image == null ? null : false

  machines = {
    app-a = {
      vm_id          = 210
      ram            = 1024
      nics           = [{ bridge = "vmbr11", cidr = "10.0.11.10/24" }]
      disk_datastore = var.app_disk_datastores.a
    }
    app-b = {
      vm_id          = 211
      ram            = 1024
      nics           = [{ bridge = "vmbr12", cidr = "10.0.12.10/24" }]
      disk_datastore = var.app_disk_datastores.b
    }
    lb = {
      vm_id = 212
      ram   = 1024
      nics = [
        { bridge = "vmbr0", cidr = "192.168.204.20/24", gateway = "192.168.204.2" },
        { bridge = "vmbr11", cidr = "10.0.11.2/24" },
        { bridge = "vmbr12", cidr = "10.0.12.2/24" }
      ]
    }
    bastion = {
      vm_id = 213
      ram   = 1024
      nics = [
        { bridge = "vmbr0", cidr = "192.168.204.21/24", gateway = "192.168.204.2" },
        { bridge = "vmbr11", cidr = "10.0.11.3/24" },
        { bridge = "vmbr12", cidr = "10.0.12.3/24" }
      ]
    }
  }

  depends_on = [module.network]
}

output "vm_ids" {
  value = merge(module.compute.vm_ids, var.vm214 == null && var.vm214_new == null ? {} : { k8s = 214 })
}
