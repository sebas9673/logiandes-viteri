#!/usr/bin/env python3
"""Exit successfully only for a complete plan that imports VM 214 without changes."""

import argparse
import json
import sys


def validate(plan, node):
    if (plan.get("errored") is not False or plan.get("complete") is False
            or plan.get("deferred_changes")):
        raise ValueError("El plan está incompleto o tiene errores")
    target = 'proxmox_virtual_environment_vm.k3s["existing"]'
    expected = f"{node}/214"
    imported = False
    managed = set()
    for resource in plan["resource_changes"]:
        change = resource["change"]
        address = resource["address"]
        actions = change["actions"]
        if resource["mode"] == "data" and actions in (["read"], ["no-op"]):
            continue
        managed.add(address)
        if actions != ["no-op"]:
            raise ValueError(f"El plan propone {actions} en {address}")
        if change.get("importing") is not None:
            if address != target or change["importing"].get("id") != expected or imported:
                raise ValueError(f"Importación inesperada en {address}")
            imported = True
    if not imported:
        raise ValueError("El plan no contiene la importación de la VM 214")
    required = {
        f'module.compute.proxmox_virtual_environment_vm.servers["{role}"]'
        for role in ("app-a", "app-b", "lb", "bastion")
    } | {
        f'module.network.proxmox_network_linux_bridge.private["{name}"]'
        for name in ("app_a", "app_b", "data")
    }
    if required - managed:
        raise ValueError("El plan omite VMs o puentes del alcance habitual")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True)
    args = parser.parse_args()
    try:
        validate(json.load(sys.stdin), args.node)
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(f"Plan rechazado: {error}")
    print("Importación de la VM 214 sin operaciones de infraestructura en este plan.")


if __name__ == "__main__":
    main()
