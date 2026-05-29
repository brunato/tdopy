# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

from collections.abc import Iterator, Callable
from decimal import Decimal, DecimalException
from enum import unique
from typing import Any, ClassVar, Generic, TypeVar, TYPE_CHECKING

from tdopy.exceptions import ExpressionError
from tdopy.utils import get_treeview, unescape

from tdopy.token import Token, nud_nullary, led_postfix, nud_prefix
from tdopy.symbol import SymbolEnum, Symbol, END_SYMBOL

if TYPE_CHECKING:
    from tdopy.parsers import Parser

T = TypeVar("T")


class RootToken(Token):
    """
    Special token type that handles parsing based on the context language. It is
    the first token returned by the tokenizer, and is the root of the AST. Must
    be loaded in the grammar. It could be derived for processing specific contexts.
    """
    label = 'root expression'

    def nud(self) -> 'RootToken':
        if not self.stop:
            # A parser for and expression language
            self[:] = self.parser.expression(),
        else:
            # A parser for a one or more statements
            self.clear()

            while self.parser.next().symbol is not END_SYMBOL:
                if self.parser.next().symbol is BaseSymbol.EOL:
                    self.parser.advance()
                elif self.parser.next().symbol in self.stop:
                    self.append(self.parser.next())
                    self.parser.advance()
                else:
                    current = self.parser.current()
                    try:
                        expr = self.parser.expression(rbp=self.rbp)
                    except ExpressionError:
                        self.append(current)
                    else:
                        self.append(expr)
        return self

    def source(self) -> str:
        return '\n'.join(tk.source() for tk in self)

    def tree(self) -> str:
        if not self.stop and len(self) == 1:
            return self[0].tree()
        return get_treeview(self)

    def evaluate(self, *args: Any, **kwargs: Any) -> Any:
        if not self.stop and len(self) == 1:
            return self[0].evaluate(*args, **kwargs)
        return [tk.evaluate(*args, **kwargs) for tk in self]

    def iter(self, *symbols: str, prune: bool = False) -> Iterator['Token']:
        return self[0].iter(*symbols, prune=prune)


class UnknownToken(Token):
    """A token for unknown symbols/names found during tokenization."""
    label = 'unknown symbol'
    regex = r'\S'

    def nud(self) -> 'UnknownToken':
        self.error(SyntaxError, 'unknown symbol')
        return self

    def led(self, token: Token) -> 'UnknownToken':
        self.error(SyntaxError, 'unknown symbol')
        return self


class SpaceToken(Token):
    regex = r'\s+'


class NameToken(Token):
    label = 'name'
    regex = r'[^\d\W]\w*'
    value: str
    nud = nud_nullary


class EolToken(Token):
    """Marks the end of a source line."""
    label = 'end-of-line'
    value: str = '\n'


class LiteralToken(Token):
    """
    Special token type for literal tokens, a string or a number for default.

    Subclassing can be done to restrict or to extend parsed literals.
    To restrict another option is to use the predefined subclasses
    (e.g.: StringToken if your language doesn't include numeric types).
    Literals that can have ambiguity with names (e.g. True/False) can
    be implemented with Token subclasses as singletons.
    """
    label = 'literal'
    regex = r'\'[^\']*\'|"[^"]*"|(?:\d+|\.\d+)(?:\.\d*)?(?:[Ee][+-]?\d+)?'
    value: str | int | float | Decimal
    nud = nud_nullary

    def parse_value(self) -> None:
        if self.string[0] in '\'"':
            self.value = unescape(self.string)
        elif 'e' in self.string or 'E' in self.string:
            try:
                self.value = float(self.string)
            except ValueError as err:
                self.error(SyntaxError, message=str(err))
        elif '.' in self.string:
            try:
                self.value = Decimal(self.string)
            except DecimalException as err:
                self.error(SyntaxError, message=str(err))
        else:
            self.value = int(self.string)


class StringToken(Token):
    label = 'string literal'
    regex = r'\'[^\']*\'|\"[^\"]*\"'
    value: str

    def parse_value(self) -> None:
        self.value = unescape(self.string)


class NumericToken(LiteralToken):
    label = 'numeric literal'
    regex = r"(?:\d+|\.\d+)(?:\.\d*)?(?:[Ee][+-]?\d+)?"


class IntegerToken(Token):
    label = 'integer literal'
    regex = r'\d+'
    value: int

    def parse_value(self) -> None:
        self.value = int(self.string)


class DecimalToken(Token):
    label = 'decimal literal'
    regex = r'(?:\d+|\.\d+)(?:\.\d*)?'
    value: Decimal

    def parse_value(self) -> None:
        try:
            self.value = Decimal(self.string)
        except DecimalException as err:
            self.error(SyntaxError, message=str(err))


class FloatToken(Token):
    label = 'float literal'
    regex = r'(?:\d+|\.\d+)(?:\.\d*)?(?:[Ee][+-]?\d+)?'
    value: float

    def parse_value(self) -> None:
        try:
            self.value = float(self.string)
        except ValueError as err:
            self.error(SyntaxError, message=str(err))


class CommentToken(Token):
    """Base class for parsing comments. For default parse line comments."""
    label = 'comment'
    stop = ('(eol)',)
    nud = nud_prefix
    led = led_postfix
    value: str

    def parse_value(self) -> None:
        self.string += self.parser.consume(*self.stop)
        self.value = self.string

    def evaluate(self, *args: Any, **kwargs: Any) -> str:
        return self.value


class ProxyToken(Token):
    """Base class for proxy tokens, used for resolving ambiguities."""
    symbols: ClassVar[tuple[Symbol, ...]] = ()

    def __str__(self) -> str:
        if not self._children:
            if not self.symbols:
                return self.symbol
            description = ', '.join(s.describe() for s in self.symbols[:-1])
            return f'{self.label} for {description} or {self.symbols[-1].describe()}'
        return ' or '.join(str(tk) for tk in self._children)


class FunctionToken(Token, Generic[T]):
    """A token for defining a function object."""
    value: Callable[..., T]

    def __init__(self,
                 parser: 'Parser',
                 string: str,
                 start: tuple[int, int],
                 func: Callable[..., T]) -> None:
        super().__init__(parser, string, start)
        self.value = func

    def __call__(self, *args: Any, **kwargs: Any) -> T:
        """Function call or instance construction."""
        return self.value(*args, **kwargs)

    def evaluate(self, *args: Any, **kwargs: Any) -> Callable[..., T]:
        """Returns the function."""
        return self.value


class ObjectToken(Token, Generic[T]):
    """A token with a value of specified type."""
    value: T

    def __init__(self,
                 parser: 'Parser',
                 string: str,
                 start: tuple[int, int],
                 obj: T) -> None:
        super().__init__(parser, string, start)
        self.value = obj

    def evaluate(self, *args: Any, **kwargs: Any) -> T:
        return self.value


@unique
class BaseSymbol(SymbolEnum):
    """Special symbols that are defined using spe."""
    SYMBOL = '(symbol)', Token
    ROOT = '(root)', RootToken
    EOL = '(eol)', EolToken
    SPACE = '(space)', SpaceToken
    UNKNOWN = '(unknown)', UnknownToken
    NAME = '(name)', NameToken
    LITERAL = '(literal)', LiteralToken
    STRING = '(string)', StringToken
    NUMERIC = '(numeric)', NumericToken
    INTEGER = '(integer)', IntegerToken
    DECIMAL = '(decimal)', DecimalToken
    FLOAT = '(float)', FloatToken
    COMMENT = '(comment)', CommentToken
    PROXY = '(proxy)', ProxyToken
    FUNCTION = '(function)', FunctionToken
    OBJECT = '(obj)', ObjectToken
