# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

import re
from abc import ABCMeta
from collections.abc import Iterable
from enum import Enum
from operator import attrgetter
from typing import Any, cast
from unicodedata import name as unicode_name

from tdopy.token import Token
from tdopy.utils import get_article


class ObjectAttrs(tuple[Any]):
    """A tuple for storing and then checking attributes of an object."""
    default: object | type = None

    _getter: attrgetter[Any]
    _attrs: tuple[str, ...] | tuple[()] = ()
    _types: tuple[type[Any], ...] | tuple[()] = ()

    @classmethod
    def __init_subclass__(cls) -> None:
        # noinspection PyArgumentList
        cls._getter = attrgetter(*cls._attrs)
        if cls.default is None:
            cls._types = ()
        else:
            types = []
            for attr in cls._attrs:
                value = getattr(cls.default, attr, None)
                types.append(object if value is None else type(value))
            cls._types = tuple(types)

    @classmethod
    def save(cls, obj: Any) -> 'ObjectAttrs':
        return cls(cls._getter(obj))

    def __init__(self, obj: Iterable[Any] = ()) -> None:
        if obj and len(self) != len(self._attrs):
            raise TypeError(f"Expected {len(self._attrs)} or 0 attributes, got {len(self)}")

    def check(self, obj: Any) -> None:
        if self == (attrs := self._getter(obj)):
            return
        elif self:
            for k in range(len(self._attrs)):
                if not isinstance(attrs[k], self[k].__class__):
                    raise TypeError(f"expected type {type(self[k])}, got {type(attrs[k])}")
                if attrs[k] != self[k]:
                    raise ValueError(f"expected '{self[k]}', got '{attrs[k]}'")
        elif self._types:
            # Not saved values, check only types a default is set.
            for k in range(len(self._attrs)):
                if not isinstance(attrs[k], self._types[k]):
                    raise TypeError(f"expected type {type(self._types[k])}, got {type(attrs[k])}")


class TokenAttrs(ObjectAttrs):
    default = Token
    _attrs = ('symbol', 'lbp', 'rbp', 'label', 'regex', 'stop', 'nud', 'led')


class Symbol(str):
    """
    Symbols for composing grammars. It's a derivation of <class 'str'> that
    is bound to a token class as a descriptor.

    :param value: the symbol string value.
    """
    _token_attrs: ObjectAttrs = TokenAttrs()

    token_class: type['Token']
    label: str
    regex: str
    regex_group: str

    @property
    def value(self) -> str:
        """Return the symbol as base string."""
        return str(self)

    def is_special(self) -> bool:
        """
        Special symbol checker. The default special symbol format is an identifier
        in enclosed within round brackets, e.g. '(root)'. Override if the grammar
        includes symbols that collide with special symbol format. An alternative
        format must replace round brackets with other delimiters, e.g. '<root>'.
        If you want to use a more brackets, e.g. '[[root]]', you must override
        also the get_identifier() method.
        """
        return len(self) > 1 and self[0] == '(' and self[-1] == ')' and self[1:-1].isidentifier()

    # noinspection PyTypeChecker
    def __new__(cls, value: str, token_class: type[Token] | None = None, **attrs: Any) -> 'Symbol':
        return str.__new__(cls, value)

    def __init__(self, value: str, token_class: type[Token] | None = None, **attrs: Any) -> None:
        if not isinstance(value, str):
            raise TypeError(f'a {str!r} instance expected, not {type(value)!r}')
        if any(s.isspace() for s in value):
            raise ValueError(f"{value!r}: a symbol cannot contain whitespaces")

        self.token_class = Token if token_class is None else token_class
        self.label = attrs.get('label', self.token_class.label)

        regex = attrs.get('regex', self.token_class.regex)
        if self.is_special():
            if not self.islower():
                raise ValueError(f"{value!r}: a special symbol must be lowercase")
            if regex:
                self.regex_group = self.get_identifier()
                self.regex = fr'(?P<{self.regex_group}>{regex})'
            else:
                self.regex_group = self.regex = ''
        else:
            self.regex_group = ''
            if regex:
                self.regex = regex
            else:
                regex = re.escape(self)
                if regex:
                    if regex[0].isalpha():
                        regex = fr'\b{regex}'
                    if regex[-1].isalpha():
                        regex = fr'{regex}\b'
                self.regex = regex

        if self.token_class is not Token and not self.token_class.symbol:
            self.token_class.symbol = self
        self.update(**attrs)

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}({super().__repr__()})'

    def __setattr__(self, key: str, value: Any) -> None:
        if key == 'token_class':
            if not isinstance(value, type) or not issubclass(value, Token):
                raise TypeError(f'a {Token!r} subclass is expected, not {value!r}')
            if key in self.__dict__:
                if self.is_owner():
                    raise AttributeError(
                        f'{self.token_class!r} is owned by {self!r}, cannot replace'
                    )
                elif not issubclass(value, self.token_class):
                    raise TypeError(f'value must be a {self.token_class!r} subclass')
        elif key in self.__dict__:
            raise AttributeError(f"can't change attribute {key!r}")
        super().__setattr__(key, value)

    def __set__(self, instance: object, value: object) -> None:
        if value is not self:
            raise AttributeError(f"{instance!r}: cannot replace 'symbol' attribute {self!r}")

    def __delete__(self, instance: object) -> None:
        raise AttributeError(f"{instance!r}: cannot delete 'symbol' attribute {self!r}")

    @property
    def lbp(self) -> int:
        return self.token_class.lbp

    @property
    def rbp(self) -> int:
        return self.token_class.rbp

    def bp(self) -> int | tuple[int, int]:
        return self.token_class.bp()

    def describe(self) -> str:
        """Returns a description of the symbol."""
        return f'{get_article(self.label)} {self.label}'

    def get_identifier(self) -> str:
        """Return an identifier for this symbol."""
        if self.is_special():
            return self[1:-1]
        elif all(c in '-_' for c in self):
            return r' '.join(unicode_name(c) for c in self).replace(' ', '_')
        elif self.isidentifier():
            return str(self)
        elif self.replace('-', '_').isidentifier():
            return self.replace('-', '_')

        s = self.replace('-', '_') if any(c.isalnum() for c in self) else self
        s = ''.join(c if c.isidentifier() else f'{unicode_name(c)}_'.title() for c in s)
        return s.replace(' ', '_')

    def get_classname(self) -> str:
        if self.label:
            name = ''.join(x.capitalize() for x in self.label.split())
        else:
            name = self.get_identifier().title().replace('_', '').replace('-', '')

        if not name.startswith('_'):
            name = '_' + name
        if 'token' not in name.lower():
            name += 'Token'
        return name

    def is_owner(self) -> bool:
        """Returns True if the symbol is an owner of the token class."""
        return self.token_class.symbol is self

    def update(self, **attrs: Any) -> None:
        """Update the token class, creating a subclass it the token is not owned."""
        if len(attrs) <= int('__module__' in attrs) and self.token_class.symbol == self:
            return
        if self._token_attrs:
            raise AttributeError(f"can't update the token class: {self!r} is frozen")
        elif isinstance(self, SymbolEnum):
            if self.token_class.symbol == self:
                raise TypeError(f"cannot update the token class of a {type(self)!r}")
            self.token_class.symbol = self
            return

        if self.token_class.symbol is self:
            if any(a in attrs for a in ('regex', 'label')):
                raise AttributeError("attributes 'regex' and 'label' cannot be changed")

            for key, value in attrs.items():
                setattr(self.token_class, key, value)
            return

        if self.token_class.__name__.startswith('_'):
            raise TypeError(f"cannot use a protected/private {self.token_class!r} as base")

        # Consider the token as base
        name = attrs.pop('name', None)
        if isinstance(name, str):
            if not name.isidentifier():
                raise TypeError(f"'name' must be a valid identifier, not {name!r}")
        elif name is not None:
            raise TypeError(f'a {str!r} instance expected, not {type(name)!r}')

        if not name:
            name = self.get_classname()

        attrs['symbol'] = self
        cls = cast(type[Token], cast(object, ABCMeta(name, (self.token_class,), attrs)))
        assert isinstance(cls, type) and issubclass(cls, Token), cls
        self.token_class = cls

    def freeze(self) -> None:
        """Freezes the symbol, preventing any further update to token class."""
        if not self._token_attrs:
            self._token_attrs = type(self._token_attrs).save(self.token_class)

    def is_frozen(self) -> bool:
        """Returns True if the symbol is frozen."""
        return len(self._token_attrs) > 0

    def check(self) -> None:
        """Check token class attributes integrity."""
        if self._token_attrs:
            self._token_attrs.check(self.token_class)


class SymbolEnum(Symbol, Enum):
    """Special symbols that are defined using predefined classes."""

    @classmethod
    def _missing_(cls, value: object) -> Symbol | None:
        for member in cls:
            if member.name == value or member.value == value:
                return member
        return None


class SymbolRegistry:
    """
    A registry of symbol enum classes, that stores an internal registry for lookups.
    The enumeration must include common set of symbols, required by tokenizer.
    """
    def __init__(self, symbols: type[SymbolEnum]) -> None:
        self.symbols = symbols
        self._registry: dict[str, Symbol] = {}
        for symbol in symbols:
            self._registry[symbol._value_] = symbol

        # Symbols that the SymbolEnum subclass must implement.
        self.SYMBOL = symbols('SYMBOL')
        self.ROOT = symbols('ROOT')
        self.EOL = symbols('EOL')
        self.SPACE = symbols('SPACE')
        self.UNKNOWN = symbols('UNKNOWN')

    def __call__(self, value: str) -> Symbol:
        if value in self._registry:
            return self._registry[value]
        return self.symbols(value)

    def __contains__(self, symbol: str) -> bool:
        return symbol in self._registry or symbol in self.symbols


###
# Fixed symbols

END_SYMBOL = Symbol('(end)', label='end-of-source')
SKIP_SYMBOL = Symbol('(skip)', label='skipped symbol')
OTHER_SYMBOL = Symbol('other', label='other symbol')
