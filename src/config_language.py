"""Parser and evaluator for the variant 27 configuration language."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

import pyparsing as pp


class ConfigError(Exception):
    """Base class for configuration language errors."""


class EvaluationError(ConfigError):
    """Raised when a valid program cannot be evaluated."""


@dataclass(frozen=True)
class Number:
    """Integer literal node."""

    value: int


@dataclass(frozen=True)
class String:
    """String literal node."""

    value: str


@dataclass(frozen=True)
class Array:
    """Array literal node."""

    items: Sequence[Any]


@dataclass(frozen=True)
class Reference:
    """Reference to a named constant."""

    name: str


@dataclass(frozen=True)
class Operation:
    """Prefix constant operation node."""

    operator: str
    operands: Sequence[Any]


@dataclass(frozen=True)
class Definition:
    """Constant definition node."""

    name: str
    value: Any


def _number_action(tokens: pp.ParseResults) -> Number:
    """Build an integer literal node."""
    return Number(int(tokens[0]))


def _string_action(tokens: pp.ParseResults) -> String:
    """Build a string literal node."""
    return String(tokens[0])


def _reference_action(tokens: pp.ParseResults) -> Reference:
    """Build a constant reference node."""
    return Reference(tokens[0])


def _array_action(tokens: pp.ParseResults) -> Array:
    """Build an array literal node."""
    return Array(tuple(tokens))


def _operation_action(tokens: pp.ParseResults) -> Operation:
    """Build an operation node from its operator and operands."""
    return Operation(str(tokens[0]), tuple(tokens[1:]))


def _definition_action(tokens: pp.ParseResults) -> Definition:
    """Build a constant definition node."""
    return Definition(str(tokens[0]), tokens[1])


def _build_grammar() -> pp.ParserElement:
    """Create the complete grammar for the language."""
    identifier = pp.Regex(r"[_a-zA-Z]+")
    integer = pp.Regex(r"[+-]?\d+").setParseAction(_number_action)
    string = pp.QuotedString('"', escChar="\\")
    string = string.setParseAction(_string_action)

    value = pp.Forward()
    expression = pp.Forward()
    operand = pp.Forward()
    array = pp.Forward()

    reference = identifier.copy().setParseAction(_reference_action)
    operator = pp.oneOf("+ - * pow")

    prefix = (
        pp.Suppress("?{")
        + operator
        + operand
        + operand
        + pp.Suppress("}")
    )
    prefix.setParseAction(_operation_action)

    pow_call = (
        pp.Suppress("?{pow(")
        + operand
        + pp.Suppress(",")
        + operand
        + pp.Suppress(")}")
    )
    pow_call.setParseAction(lambda tokens: Operation("pow", tuple(tokens)))
    expression <<= pow_call | prefix

    array <<= (
        pp.Suppress(pp.Keyword("array"))
        + pp.Suppress("(")
        + pp.delimitedList(value)
        + pp.Suppress(")")
    )
    array.setParseAction(_array_action)

    value <<= expression | integer | string | array
    operand <<= expression | integer | reference

    definition = (
        pp.Suppress("(")
        + pp.Suppress(pp.Keyword("define"))
        + identifier
        + value
        + pp.Suppress(")")
        + pp.Suppress(";")
    )
    definition.setParseAction(_definition_action)

    return pp.ZeroOrMore(definition) + pp.StringEnd()


GRAMMAR = _build_grammar()


def _syntax_message(source: str, error: pp.ParseBaseException) -> str:
    """Format a pyparsing error with a source location."""
    line = source.splitlines()[error.lineno - 1] if error.lineno else ""
    return (
        f"syntax error at line {error.lineno}, column {error.col}: "
        f"{error.msg}.\n{line}\n{' ' * (error.col - 1)}^"
    )


def parse(source: str) -> List[Definition]:
    """Parse source text and return constant definitions."""
    try:
        result = GRAMMAR.parse_string(source, parse_all=True)
    except pp.ParseBaseException as error:
        raise ConfigError(_syntax_message(source, error)) from error
    return list(result)


def _require_integer(value: Any, operation: str) -> int:
    """Ensure an operation operand is an integer."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise EvaluationError(
            f"operation '{operation}' accepts integer operands only"
        )
    return value


def _evaluate_operation(
    operation: Operation,
    resolve: Any,
) -> int:
    """Evaluate one numeric constant operation."""
    if len(operation.operands) != 2:
        raise EvaluationError(
            f"operation '{operation.operator}' requires two operands"
        )
    left_value = _evaluate(operation.operands[0], resolve)
    left = _require_integer(left_value, operation.operator)
    right = _require_integer(
        _evaluate(operation.operands[1], resolve), operation.operator
    )
    if operation.operator == "+":
        return left + right
    if operation.operator == "-":
        return left - right
    if operation.operator == "*":
        return left * right
    if operation.operator == "pow":
        if right < 0:
            raise EvaluationError("pow exponent must be non-negative")
        return left**right
    raise EvaluationError(f"unknown operation '{operation.operator}'")


def _evaluate(node: Any, resolve: Any) -> Any:
    """Evaluate an AST node recursively."""
    if isinstance(node, (Number, String)):
        return node.value
    if isinstance(node, Array):
        return [_evaluate(item, resolve) for item in node.items]
    if isinstance(node, Reference):
        return resolve(node.name)
    if isinstance(node, Operation):
        return _evaluate_operation(node, resolve)
    raise EvaluationError(f"unsupported AST node: {type(node).__name__}")


def evaluate(definitions: Sequence[Definition]) -> Dict[str, Any]:
    """Evaluate all definitions and return a JSON-compatible mapping."""
    nodes: Dict[str, Any] = {}
    for definition in definitions:
        if definition.name in nodes:
            raise EvaluationError(
                f"constant '{definition.name}' is defined more than once"
            )
        nodes[definition.name] = definition.value

    values: Dict[str, Any] = {}
    active: List[str] = []

    def resolve(name: str) -> Any:
        """Resolve one constant, detecting unknown names and cycles."""
        if name in values:
            return values[name]
        if name not in nodes:
            raise EvaluationError(f"unknown constant '{name}'")
        if name in active:
            cycle = " -> ".join(active + [name])
            raise EvaluationError(f"cyclic constant reference: {cycle}")
        active.append(name)
        values[name] = _evaluate(nodes[name], resolve)
        active.pop()
        return values[name]

    for name in nodes:
        resolve(name)
    return values
