# coding: utf-8
import argparse
import os
import sys
import yaml


def traverse_and_set(user_provided, root_diff, path):
    k = root_diff
    for item in path[:-1]:
        if item not in k.keys():
            k[item] = {}
        k = k.get(item)
    k[path[-1]] = user_provided


def filter_defaults(base, user_provided, root_diff, path=[], strict=False):
    if type(user_provided) is dict:
        for key in user_provided.keys():
            if base is None or type(base) is str:
                traverse_and_set(user_provided.get(key), root_diff, path + [key])
                continue
            if not strict and key not in base.keys():
                traverse_and_set(user_provided.get(key), root_diff, path + [key])
            elif key in base.keys():
                filter_defaults(base.get(key), user_provided.get(key), root_diff, path=path + [key], strict=strict)
    elif type(user_provided) is list:
        if user_provided != base:
            traverse_and_set(user_provided, root_diff, path)
    else:
        if base != user_provided:
            traverse_and_set(user_provided, root_diff, path)


def default_config_path():
    return os.path.expanduser(os.path.join("~", ".config", "yamldiff", "config.yaml"))


def load_config(config_path=None, explicit=False):
    path = config_path if config_path is not None else default_config_path()
    if not os.path.exists(path):
        if explicit:
            raise FileNotFoundError(f"Config file not found: {path}")
        return {}

    with open(path, 'r') as config_file:
        data = yaml.safe_load(config_file)

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a YAML mapping: {path}")
    return data


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Tool to identify diffs between values.yaml and default")
    parser.add_argument("files", nargs="+", metavar="values.yaml",
                        help="Either [default_values.yaml customized.yaml], or just [customized.yaml] when default_values is set in the config file.")
    parser.add_argument("-c", "--config", default=None, type=str,
                        help="Path to YAML config file (defaults to ~/.config/yamldiff/config.yaml if present).")
    parser.add_argument("-o", "--output", default=None, type=str,
                        help="Write to filename. If not specified, output is written to stdout.")
    parser.add_argument("-s", "--strict", default=None, action=argparse.BooleanOptionalAction,
                        help="strict mode will drop all options not in default values.yaml.")
    args = parser.parse_args(argv)

    try:
        config = load_config(config_path=args.config, explicit=args.config is not None)
    except (OSError, ValueError, yaml.YAMLError) as err:
        parser.error(str(err))

    if len(args.files) == 2:
        default_values, user_customized_values = args.files
    elif len(args.files) == 1:
        cfg_default = config.get("default_values")
        if not isinstance(cfg_default, str) or not cfg_default:
            parser.error("default_values must be provided as an argument or as a string in the config file")
        default_values = os.path.expanduser(cfg_default)
        user_customized_values = args.files[0]
    else:
        parser.error("expected 1 or 2 YAML file arguments: [default_values.yaml] customized.yaml")

    if args.output is not None:
        output = args.output
    else:
        cfg_output = config.get("output")
        if cfg_output is not None and not isinstance(cfg_output, str):
            parser.error("config option 'output' must be a string")
        output = os.path.expanduser(cfg_output) if cfg_output is not None else None

    if args.strict is not None:
        strict = args.strict
    else:
        raw_strict = config.get("strict", False)
        if not isinstance(raw_strict, bool):
            parser.error("config option 'strict' must be a boolean")
        strict = raw_strict

    return argparse.Namespace(
        default_values=default_values,
        user_customized_values=user_customized_values,
        output=output,
        strict=strict,
        config=args.config,
    )


def main(argv=None):
    root_diff = {}
    path = []

    args = parse_args(argv)

    with open(args.default_values, 'r') as default_values:
        default_v = yaml.safe_load(default_values)

    with open(args.user_customized_values, 'r') as overwritten_values:
        overwritten_v = yaml.safe_load(overwritten_values)

    filter_defaults(default_v, overwritten_v, root_diff, path, args.strict)

    if args.output:
        with open(args.output, 'w') as outfile:
            yaml.dump(root_diff, outfile, sort_keys=False)
    else:
        yaml.dump(root_diff, sys.stdout, sort_keys=False)


if __name__ == "__main__":
    main()
