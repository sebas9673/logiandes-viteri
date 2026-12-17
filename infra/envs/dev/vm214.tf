# Incorporación de la VM existente. Los valores se levantan de Proxmox;
# el valor null conserva el alcance anterior del entorno.
variable "vm214" {
  description = "Configuración observada de la VM 214 para importación. No usar como plantilla de creación."
  type = object({
    node_name     = string
    name          = string
    started       = bool
    on_boot       = bool
    protection    = bool
    pool_id       = optional(string)
    description   = optional(string)
    tags          = optional(list(string))
    bios          = string
    machine       = string
    boot_order    = list(string)
    scsi_hardware = string
    kvm_arguments = optional(string)
    ostype        = string
    agent_enabled = bool
    cpu = object({
      cores   = number
      sockets = number
      type    = string
      flags   = optional(list(string))
    })
    memory = object({
      dedicated = number
      floating  = number
    })
    disks = list(object({
      interface         = string
      datastore_id      = string
      file_format       = string
      path_in_datastore = string
      size              = number
      aio               = optional(string)
      backup            = optional(bool)
      cache             = optional(string)
      discard           = optional(string)
      iothread          = optional(bool)
      queues            = optional(number)
      replicate         = optional(bool)
      serial            = optional(string)
      ssd               = optional(bool)
    }))
    nics = list(object({
      bridge       = string
      mac_address  = string
      model        = string
      firewall     = bool
      enabled      = optional(bool, true)
      disconnected = optional(bool)
      mtu          = optional(number)
      queues       = optional(number)
      rate_limit   = optional(number)
      vlan_id      = optional(number)
      trunks       = optional(string)
    }))
  })
  default = null

  validation {
    condition = var.vm214 == null ? true : (
      length(var.vm214.disks) > 0 && length(var.vm214.nics) > 0 &&
      alltrue([for disk in var.vm214.disks : disk.datastore_id != "" && disk.path_in_datastore != "" && disk.size > 0]) &&
      alltrue([for nic in var.vm214.nics : nic.bridge != "" && can(regex("(?i)^([0-9a-f]{2}:){5}[0-9a-f]{2}$", nic.mac_address))])
    )
    error_message = "VM 214 requiere discos existentes identificados y NIC con puente y MAC observados."
  }
}

locals {
  vm214 = var.vm214 == null ? {} : { existing = var.vm214 }
}

# Si la VM deja de existir, la lectura falla en vez de preparar una VM nueva.
data "proxmox_vm" "k3s_existing" {
  for_each  = local.vm214
  node_name = each.value.node_name
  id        = 214
}

import {
  for_each = local.vm214
  to       = proxmox_virtual_environment_vm.k3s[each.key]
  id       = "${each.value.node_name}/214"
}

resource "proxmox_virtual_environment_vm" "k3s" {
  for_each = local.vm214

  node_name     = data.proxmox_vm.k3s_existing[each.key].node_name
  vm_id         = 214
  name          = each.value.name
  started       = each.value.started
  on_boot       = each.value.on_boot
  protection    = each.value.protection
  pool_id       = each.value.pool_id
  description   = each.value.description
  tags          = each.value.tags
  bios          = each.value.bios
  machine       = each.value.machine
  boot_order    = each.value.boot_order
  scsi_hardware = each.value.scsi_hardware
  kvm_arguments = each.value.kvm_arguments

  lifecycle {
    prevent_destroy = true
  }

  agent {
    enabled = each.value.agent_enabled
  }

  cpu {
    cores   = each.value.cpu.cores
    sockets = each.value.cpu.sockets
    type    = each.value.cpu.type
    flags   = each.value.cpu.flags
  }

  memory {
    dedicated = each.value.memory.dedicated
    floating  = each.value.memory.floating
  }

  operating_system {
    type = each.value.ostype
  }

  network_device = each.value.nics

  dynamic "disk" {
    for_each = each.value.disks
    content {
      interface         = disk.value.interface
      datastore_id      = disk.value.datastore_id
      path_in_datastore = disk.value.path_in_datastore
      file_format       = disk.value.file_format
      size              = disk.value.size
      aio               = disk.value.aio
      backup            = disk.value.backup
      cache             = disk.value.cache
      discard           = disk.value.discard
      iothread          = disk.value.iothread
      queues            = disk.value.queues
      replicate         = disk.value.replicate
      serial            = disk.value.serial
      ssd               = disk.value.ssd
    }
  }
}
