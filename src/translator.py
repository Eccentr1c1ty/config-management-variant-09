"""Parse the configuration language and emit YAML."""

import json
from decimal import Decimal
from pathlib import Path

import yaml
from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError


class ConfigError(ValueError):
    """Report a syntax or translation error."""


PARSER = Lark.open(
    str(Path(__file__).with_name("config.lark")),
    parser="lalr",
    propagate_positions=True,
)


@v_args(meta=True, inline=True)
class Evaluator(Transformer):
    """Evaluate declarations in source order using a fresh constant table."""

    def __init__(self):
        super().__init__()
        self.constants = {}

    def start(self, meta, *items):
        return items[-1]

    def declaration(self, meta, name, value):
        if name in self.constants:
            raise ConfigError(f"строка {name.line}, столбец {name.column}: "
                              f"константа «{name}» уже объявлена")
        self.constants[name] = value

    def reference(self, meta, name):
        if name not in self.constants:
            raise ConfigError(f"строка {name.line}, столбец {name.column}: "
                              f"константа «{name}» не объявлена")
        return self.constants[name]

    def number(self, meta, token):
        return Decimal(token)

    def string(self, meta, token):
        try:
            return json.loads(token)
        except json.JSONDecodeError as error:
            column = token.column + error.pos
            raise ConfigError(
                f"строка {token.line}, столбец {column}: некорректная строка"
            ) from error

    def array(self, meta, *values):
        return list(values)


class ConfigDumper(yaml.SafeDumper):
    """Print expanded arrays and preserve decimal digits in YAML."""

    def ignore_aliases(self, data):
        return True


def represent_decimal(dumper, value):
    """Represent a decimal as a YAML number without binary rounding."""
    return dumper.represent_scalar("tag:yaml.org,2002:float", format(value, "f"))


ConfigDumper.add_representer(Decimal, represent_decimal)


def translate(source):
    """Convert one configuration document to YAML or raise ConfigError."""
    try:
        tree = PARSER.parse(source)
        value = Evaluator().transform(tree)
    except UnexpectedInput as error:
        context = error.get_context(source).rstrip()
        raise ConfigError(
            f"строка {error.line}, столбец {error.column}: "
            f"синтаксическая ошибка\n{context}"
        ) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from error
        raise

    return yaml.dump(value, Dumper=ConfigDumper, allow_unicode=True)

