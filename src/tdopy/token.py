# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

from collections.abc import Callable, Iterator, MutableSequence, Sequence
from operator import attrgetter
from abc import abstractmethod
from typing import TypeVar, TypeAlias, Any, overload, ClassVar, Union, Generic, TYPE_CHECKING

from tdopy.utils import shorten, get_treeview, get_underline

if TYPE_CHECKING:
    from tdopy.parsers import Parser

TK = TypeVar('TK', bound='Token')
MT = TypeVar('MT', bound='TokenMethodType[Token]')

TokenMethodType: TypeAlias = Callable[[TK], Any] | Callable[[TK, Any], Any]

start_attribute = attrgetter('start')


class Node(MutableSequence[TK]):
    """Generic abstract base for deriving concrete node types for a tree."""
    __slots__ = ()
    _children: MutableSequence[TK] | tuple[()]

    @abstractmethod
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise NotImplementedError

    @overload
    def __getitem__(self, i: int) -> TK:  # pragma: no cover
        ...

    @overload
    def __getitem__(self, s: slice) -> MutableSequence[TK]:  # pragma: no cover
        ...

    def __getitem__(self, i: int | slice) -> TK | MutableSequence[TK]:
        return self._children[i]

    def __setitem__(self, i: int | slice, o: Any) -> None:
        if isinstance(self._children, tuple):
            self._children = []
        self._children[i] = o

    def __delitem__(self, i: int | slice) -> None:
        if isinstance(self._children, tuple):
            self._children = []
        del self._children[i]

    def __len__(self) -> int:
        return len(self._children)

    def __iter__(self) -> Iterator[TK]:
        return iter(self._children)

    def insert(self, i: int, item: TK) -> None:
        if isinstance(self._children, tuple):
            self._children = []
        self._children.insert(i, item)


class Token(Node['Token']):
    """
    Token base class for defining a parser based on Pratt's method.

    Each token instance is a list-like object. The number of token's items is
    the arity of the represented operator, where token's items are the operands.
    Nullary operators are used for symbols, names and literals. Tokens with items
    represent the other operators (unary, binary and so on).

    Each token class has a *symbol*, a *lbp* (left binding power) value and an *rbp*
    (right binding power) value, that are used in the sense described by the Pratt's
    method. In this implementation, token classes include additional attributes to
    reduce the burden of writing additional code for token processing in standard cases.
    A set of predefined specializations of the base token class and methods can be used
    as bases for building new token types in grammars.

    The tokens of the grammars that have a string as a symbol are strictly related
    with that symbol so we will refer to them as *symbol-tokens*.
    Token with numeric enum as a symbol are not strictly related to a specific symbol,
    and are specialized to represents a class of objects, so we will refer to them as
    *special-tokens*.

    :ivar parser: The parser instance that creates the token instance.
    :ivar string: The source string of the token.
    :ivar start: The start row and column of the token.
    :ivar value: The token value. Base class set value to `None`, subclasses can
    specialize the type and initialization of this value.

    :cvar symbol: the symbol that identity the token type. Cannot be empty except \
    for Token base class.
    :cvar lbp: Pratt's left binding power, defaults to 0.
    :cvar rbp: Pratt's right binding power, defaults to 0.
    :cvar label: a label that can be set in subclasses to describe token string \
    value. For default use the special symbol stripped by parenthesis. If a class \
    name is not defined the label is used also to define the name of token type.
    :cvar regex: an optional regular expression to use for building the tokenizer. \
    Defaults to empty string, that imply the usage of token's symbol on building \
    the tokenizer pattern. Set None if the token has to be ignored by tokenizer.
    :cvar stop: is used as a stop criteria for processing comments or multiline \
    sources. Contains the symbols that satisfy the condition. Defaults to empty \
    tuple, that means no stop criteria is set for the token.
    """

    symbol: ClassVar[str] = ''
    """Symbol bound to Token, must replace each time a token type is subclassed."""

    # The base Token class is not instantiable, it must be derived to create a __dict__.
    # Creating a new set of bases with __slots__ allow to create slots-only tokens.
    __slots__ = ()

    # Token class attributes
    lbp: ClassVar[int] = 0      # TDOP left binding power
    rbp: ClassVar[int] = 0      # TDOP right binding power
    label: ClassVar[str] = ''
    regex: ClassVar[str] = ''
    stop: ClassVar[Sequence[str]] = ()

    parser: 'Parser'
    _children: MutableSequence[Token] | tuple[()] = ()
    value: Any = None

    @classmethod
    def bp(cls) -> int | tuple[int, int]:
        """Returns the binding power/powers."""
        return (cls.lbp, cls.rbp) if cls.lbp != cls.rbp else cls.rbp

    def __init__(self, parser: 'Parser', string: str, start: tuple[int, int]) -> None:
        self.parser = parser
        self.string = string
        self.start = start

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Token):
            return self.symbol == other.symbol and self.value == other.value
        return False

    def __str__(self) -> str:
        if self.value is not None:
            return f'{self.value!r} {self.label}'
        else:
            return f'{shorten(self.string, 32)!r} {self.label}'

    def __repr__(self) -> str:
        return '{name}({value!r}, bp={bp!r}, start={start!r})'.format(
            name=self.__class__.__name__,
            value=shorten(self.string, 32) if self.value is None else self.value,
            bp=self.bp(),
            start=self.start
        )

    def describe(self) -> str:
        """Returns a description of a token instance."""
        return f'{self} at {self.position}'

    def parse_value(self) -> None:
        """Parse and set the token value."""

    @property
    def verbose(self) -> bool:
        return self.parser.verbose

    @property
    def row(self) -> int:
        return self.start[0]

    @property
    def line(self) -> str:
        return self.parser.get_lines([self.start[0]])[0]

    @property
    def column(self) -> int:
        return self.start[1] + 1

    @property
    def position(self) -> str:
        return f'line {self.row}, column {self.column}'

    @property
    def end(self) -> tuple[int, int]:
        return self.start[0] + self.string.count('\n'), self.start[1] + len(self.string)

    def arity(self) -> int:
        return sum(not tk.symbol == '(symbol)' for tk in self._children)

    def left(self) -> Union['Token', None]:
        if self._children and self._children[0].start < self.start:
            return self._children[0]
        return None

    def tree(self) -> str:
        """Returns a tree representation string of the token and its descendants."""
        return get_treeview(self)

    def source(self) -> str:
        """Returns the source string related to the token and its descendants."""
        start = min(tk.start for tk in self.iter())
        end = max(tk.end for tk in self.iter())
        lines = self.parser.get_lines(list(range(start[0], end[0] + 1)))
        lines[-1] = lines[-1][:end[1]]
        lines[0] = lines[0][start[1]:]
        return '\n'.join(lines)

    def nud(self) -> 'Token':
        """Pratt's null denotation method"""
        self.error(SyntaxError, f'unexpected {self}')
        return self
    nud.__name__ = 'nud_invalid'

    def led(self, left: 'Token') -> 'Token':
        """Pratt's left denotation method"""
        self.error(SyntaxError, f'unexpected {self}')
        return self
    led.__name__ = 'led_invalid'

    def evaluate(self, *args: Any, **kwargs: Any) -> Any:
        """Evaluation method. The default implementation simply evaluates the value."""
        return self.value

    def child(self, i: int, cls: type[TK]) -> TK:
        """Returns a child of the provided token type instance or raises an exception."""
        if not self._children:
            raise TypeError(f'{self!r} has no children')
        child = self._children[i]
        if not isinstance(child, cls):
            raise TypeError(f'child at index {i} of {self!r} is not a {cls!r}')
        return child

    def iter(self, *symbols: str, prune: bool = False) -> Iterator['Token']:
        """
        Iterates the token's tree yielding nodes.

        :param symbols: the symbols to match against the token's symbols. If no symbol \
        is provided, defaults to all symbols.
        :param prune: if true, prunes subtrees whose symbol matches the provided symbols.
        """
        if not self._children:
            if not symbols or self.symbol in symbols:
                yield self
            return

        def descendants_or_self(node: Token) -> Iterator[Token]:
            if not prune or prune_filter(node):
                yield node
                for child in node:
                    yield from descendants_or_self(child)

        def prune_filter(t: Token) -> bool:
            return t.symbol == symbols[0]

        if not symbols:
            generator = descendants_or_self(self)
        elif prune:
            generator = descendants_or_self(self)
        else:
            generator = filter(lambda t: t.symbol in symbols, descendants_or_self(self))

        yield from sorted(generator, key=start_attribute)

    def expected(self, *symbols: str, message: str = '') -> None:
        if symbols and self.symbol not in symbols:
            if not message:
                chunks = [
                    symbol.describe() for symbol in map(self.parser.grammar.get_symbol, symbols)
                    if symbol is not None
                ]
                if len(chunks) > 1:
                    message = f"expected {', '.join(chunks[:-1])} or {chunks[-1]}"
                else:
                    message = f'expected {chunks[-1]}'

            self.error(SyntaxError, message)

    def unexpected(self, *symbols: str, message: str = '') -> None:
        if not symbols or self.symbol in symbols:
            self.error(SyntaxError, message or f'unexpected token {self}')

    def error(self, exc_type: type[Exception], message: str = '') -> Exception:
        """
        Create an error message and raise an exception. If the parser is set for
        tracking errors the exception is collected and an .
        """
        if not message and exc_type.__name__.endswith('Error'):
            message = f"invalid {exc_type.__name__[:-len('Error')]}"

        if not message:
            message = f"{self} at {self.position}"
        elif str(self) in message:
            message = f"{self.position}: {message}"
        else:
            message = f"{self} at {self.position}: {message}"

        if self.parser.verbose:
            line = self.line.replace('\t', ' ')
            end = self.start[1] + len(self.string.replace('\t', ' '))
            underline = get_underline(line, self.start[1], end=end)
            message = f'{message}\n\n  {line[:200]}\n  {underline[:200]}'

        error = exc_type(message)
        if isinstance(self.parser.errors, list):
            # Don't raise if a list for tracking errors is provided.
            self.parser.errors.append((self, error))
            return error
        raise error


class MethodRegistry(Generic[MT]):
    """
    Registry for methods. The keys must be prefixes by one of the names
    provided for creating the registry instance. Other methods can be
    added if they not collides with existing ones, otherwise create a
    new registry and use it in a derived Grammar class that overrides
    *get_method()*.
    """
    def __init__(self, names: list[str]):
        self.names = names
        self._functions: dict[str, MT] = {}

    def register(self, func: MT, name: str | None = None) -> None:
        assert callable(func), 'func must be callable'
        if name is None:
            key = func.__name__
        else:
            key = f"{name}_{func.__name__}"

        parts = key.partition('__' if '__' in key else '_')
        if parts[0] == key:
            raise ValueError(f"invalid method name {name!r}")
        if key in self._functions:
            raise ValueError(f"duplicate method name {key}")
        self._functions[key] = func

    def get(self, name: str) -> MT | None:
        if name in self._functions:
            return self._functions[name]

        for func in self._functions.values():
            if func.__name__ == name:
                return func
        return None

    def unregister(self, name: str) -> None:
        if name in self._functions:
            del self._functions[name]

    def __contains__(self, item: MT | str) -> bool:
        if isinstance(item, str):
            return item in self._functions
        else:
            return any(item is func for func in self._functions.values())


def nud_invalid(self: TK | Token) -> TK | Token:
    self.error(SyntaxError, f'unexpected {self}')
    return self


def nud_nullary(self: TK | Token) -> TK | Token:
    return self


def nud_prefix(self: TK | Token) -> TK | Token:
    self[:] = self.parser.expression(rbp=self.rbp),
    return self


def nud_prefix_skip(self: TK | Token) -> TK | Token:
    self[:] = self.parser.expression(rbp=self.rbp),
    return self[0]


def led_invalid(self: TK | Token, left: TK | Token) -> TK | Token:
    self[:] = left,
    self.error(SyntaxError, f'unexpected {self}')
    return self


def led_postfix(self: TK | Token, left: TK | Token) -> TK | Token:
    self[:] = left,
    return self


def led_infix(self: TK | Token, left: TK | Token) -> TK | Token:
    self[:] = left, self.parser.expression(self.rbp)
    return self


def led_infixr(self: TK | Token, left: TK | Token) -> TK | Token:
    self[:] = left, self.parser.expression(self.lbp - 1)
    return self


def led_postfix_skip(self: TK | Token, left: TK | Token) -> TK | Token:
    """A 'led' method that skips the token and returns *left* Token."""
    self[:] = left,
    return left


method_registry: MethodRegistry[TokenMethodType[Token]]

method_registry = MethodRegistry(['nud', 'led'])
method_registry.register(nud_invalid)
method_registry.register(nud_nullary)
method_registry.register(nud_prefix)
method_registry.register(nud_prefix_skip)
method_registry.register(led_invalid)
method_registry.register(led_postfix)
method_registry.register(led_infix)
method_registry.register(led_infixr)
method_registry.register(led_postfix_skip)
