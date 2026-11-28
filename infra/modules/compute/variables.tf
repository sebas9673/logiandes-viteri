variable "node_name" {
  type = string
}

variable "image_id" {
  type = string
}

variable "ssh_public_key" {
  type = string
}

variable "start_vms" {
  description = "Estado de arranque deseado. Usar false solo al crear un laboratorio aislado sin KVM."
  type        = bool
  default     = true
}

variable "start_on_boot" {
  description = "Autoarranque en Proxmox. null conserva el valor por defecto del proveedor."
  type        = bool
  default     = null
}

variable "machines" {
  type = map(object({
    vm_id          = number
    ram            = number
    disk_datastore = optional(string, "local-lvm")
    nics = list(object({
      bridge  = string
      cidr    = string
      gateway = optional(string)
    }))
  }))
}
