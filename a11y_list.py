#!/usr/bin/env python3
import argparse
import os
import logging
import sys

import gi
print(gi.__version__)

gi.require_version('Atspi', '2.0')
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib, Atspi, GObject

logging.basicConfig(level=logging.DEBUG)

# Read the custom D-Bus address from the environment
DBUS_ADDRESS = os.getenv("AT_SPI_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/at-spi/bus")

logging.info("Connecting to bus %s", DBUS_ADDRESS)
connection = Gio.DBusConnection.new_for_address_sync(
    address=DBUS_ADDRESS,
    flags=Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
    Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
    # Gio.DBusConnectionFlags.CROSS_NAMESPACE,
    observer=None,
    cancellable=None
)

def get_dbus_names():
    """Retrieve a list of unique D-Bus names from the accessibility bus."""
    proxy = Gio.DBusProxy.new_sync(
        connection, Gio.DBusProxyFlags.NONE, None,
        "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", None
    )

    return proxy.call_sync(
        "ListNames", None, Gio.DBusCallFlags.NONE, -1, None
    ).unpack()[0]


def get_accessible_property(proxy, prop):
    """Get a property from an Accessible object, handling missing values gracefully."""
    try:
        value = proxy.get_cached_property(prop)
        return value.unpack() if value is not None else None
    except AttributeError:
        return None


def get_accessible_root(bus_name):
    """Retrieve the root accessible object of a given application."""
    proxy = Gio.DBusProxy.new_sync(
        connection, Gio.DBusProxyFlags.NONE, None,
        bus_name, "/org/a11y/atspi/accessible/root",
        "org.a11y.atspi.Accessible", None
    )

    name = get_accessible_property(proxy, "Name")
    return (bus_name, "/org/a11y/atspi/accessible/root", name)


def list_roots() -> list:
    """List all accessible roots and allow the user to select one."""
    dbus_names = get_dbus_names()
    roots = []

    for name in dbus_names:
        if name.startswith(":"):  # Ignore well-known names
            root_info = get_accessible_root(name)
            if root_info[2]:  # Only show if it has a valid name
                roots.append(root_info)
    return roots


def get_children(proxy) -> list:
    """Retrieve the child objects of an accessible object."""
    try:
        # Call GetChildren
        resp = proxy.call_sync("GetChildren", None, Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
        return [e[1] for e in resp]
    except Exception as e:
        logging.warning(f"Failed to get children: {e}")
        return []


def get_object_details(bus_name, path):
    """Retrieve detailed information (role, actions, states) about an accessible object."""
    proxy = Gio.DBusProxy.new_sync(
        connection, Gio.DBusProxyFlags.NONE, None, bus_name, path, "org.a11y.atspi.Accessible", None
    )

    name = get_accessible_property(proxy, "Name")
    role = proxy.call_sync("GetRoleName", None, Gio.DBusCallFlags.NONE, -1, None).unpack()[0]

    # Get actions
    action_proxy = Gio.DBusProxy.new_sync(
        connection, Gio.DBusProxyFlags.NONE, None, bus_name, path, "org.a11y.atspi.Action", None
    )
    try:
        num_actions = get_accessible_property(action_proxy, "NActions") or 0
        actions = [action_proxy.call_sync(
            "GetName", GLib.Variant("(i)", (i,)), Gio.DBusCallFlags.NONE, -1, None
        ).unpack()[0].upper() for i in range(num_actions)]
    except Exception as e:
        logging.debug(f"Failed to get actions for {name}: {e}")
        actions = []

    # Get states
    state = proxy.call_sync("GetState", None, Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
    # GetState returns an array but it seems like only the first element is ever non-zero
    state = state[0]

    # Convert the Atspi.StateType (based on GObject.GEnum) to a list of state names.
    state_names = []
    for state_type in Atspi.StateType.__enum_values__:
        if state & (1 << state_type):
            state_names.append(GObject.enum_to_string(Atspi.StateType, Atspi.StateType(state_type)).removeprefix("ATSPI_STATE_").lower())

    return name, role, actions, state_names


def print_tree(bus_name, path, indent=0, showing_only=False, skip_panels=True):
    """Recursively print the accessibility tree."""
    name, role, actions, states = get_object_details(bus_name, path)

    # Skip panels
    if not (skip_panels and role == "panel") and (not showing_only or "showing" in states):
        print_node(path, name, role, actions, states, indent)

    proxy = Gio.DBusProxy.new_sync(
        connection, Gio.DBusProxyFlags.NONE, None, bus_name, path, "org.a11y.atspi.Accessible", None
    )
    children = get_children(proxy)
    # logging.info(f"Found {len(children)} children for {name}: {children}")

    for child in children:
        print_tree(bus_name, child, indent + 1, showing_only, skip_panels)


def print_node(path: str, name: str, role: str, actions, states, indent=0):
    name = name or "<unnamed>"
    role = role or "<unknown role>"

    indent_str = "  " * indent
    s = f"{indent_str}- {name} ({path.removeprefix("/org/a11y/atspi/accessible/")}) ({role})"
    if states:
        s += f" [{', '.join(states)}]"
    if actions:
        s += f" [{', '.join(actions)}]"
    print(s)


def main():
    arg_parser = argparse.ArgumentParser()
    arg_parser.add_argument("--app-name", help="Name of the application to explore")
    arg_parser.add_argument("--path", help="Path of the accessible object to explore")
    arg_parser.add_argument("--showing-only", action="store_true", help="Only show objects that are currently showing")
    args = arg_parser.parse_args()

    roots = list_roots()
    if not roots:
        print("No accessible applications found.")
        exit(1)

    root = None

    if args.app_name:
        for i, (_, _, name) in enumerate(roots):
            if args.app_name in name:
                root = roots[i]
                break
        if not root:
            print(f"Application '{args.app_name}' not found.")
            exit(1)
    else:
        print("\nSelect an application root to explore:")
        for i, (_, _, app_name) in enumerate(roots):
            print(f"{i + 1}: {app_name}")

        selection = int(input("\nEnter selection: ")) - 1
        root = roots[selection]

    bus_name, root_path, root_name = root

    print(f"\nExploring accessibility tree for: {root_name}\n")

    root_path = f"/org/a11y/atspi/accessible/{args.path}" if args.path else root_path

    print_tree(bus_name, root_path, showing_only=args.showing_only)


if __name__ == "__main__":
    main()
