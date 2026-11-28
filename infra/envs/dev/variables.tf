variable "ssh_public_key_file" {
  description = "Archivo de llave pública del usuario ubuntu."
  type        = string
  default     = "~/.ssh/logiandes_ed25519.pub"
}

variable "bootstrap_image" {
  description = "Solo para un laboratorio aislado nuevo. URL fija de una imagen Ubuntu Noble QCOW2 y SHA-256 publicado."
  type = object({
    url    = string
    sha256 = string
  })
  default = null

  validation {
    condition     = var.bootstrap_image == null ? true : startswith(var.bootstrap_image.url, "https://cloud-images.ubuntu.com/") && can(regex("^[0-9a-f]{64}$", var.bootstrap_image.sha256))
    error_message = "Usa una URL HTTPS oficial de Ubuntu y un SHA-256 hexadecimal en minúsculas."
  }
}

variable "start_vms" {
  description = "Mantener true en el laboratorio activo. false es para crear VMs detenidas en un nodo aislado."
  type        = bool
  default     = true
}

variable "app_disk_datastores" {
  description = "Pools de discos para APP A y APP B. No cambiar los valores en el laboratorio activo sin plan de migración."
  type        = object({ a = string, b = string })
  default     = { a = "local-lvm", b = "local-lvm" }
}
