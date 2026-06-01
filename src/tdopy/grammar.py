# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

import re
import sys
from collections import namedtuple
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from functools import cached_property
from types import MappingProxyType
from typing import Any

from tdopy.exceptions import GrammarError
from tdopy.symbol import Symbol, SymbolEnum, SymbolRegistry, SKIP_SYMBOL, OTHER_SYMBOL
from tdopy.bases import BaseSymbol
from tdopy.token import TK, TokenMethodType, Token, method_registry
from tdopy.utils import get_tableview


class PatternInfo(namedtuple('PatternInfo', 'pattern matchings')):
    """
    Provide regex pattern info for a grammar instance.

    :param pattern: compiled regular expression pattern.
    :param matchings: a tuple that matches the group index with a Symbol.
    """
    pattern: re.Pattern[str]
    matchings: tuple[Symbol, ...]


def regex_sort_key(symbol: Symbol) -> int:
    if not symbol:
        return 0

    match symbol.regex_group:
        case '':
            return -len(symbol)
        case 'literal', 'string', 'numeric', 'integer', 'float', 'decimal':
            return -10000
        case 'name':
            return 1
        case 'space':
            return 2
        case 'unknown':
            return 3
        case _:
            return -9999


class Grammar(Mapping[str, Symbol]):
    """
    A mapping that define the grammar of the language. A grammar includes all the
    symbols that can be recognized, in association with token classes designed to
    parse the symbol in a TDOP parsing context. A grammar is valid if contains at
    least the symbol 'end'.

    :param: symbols: another mapping of symbol names to token type.
    :param: verbose: if `True` information about each registration is printed.
    :param: module: define if and where to register new local token classes as \
    globals. For default register to the last registered global class or function, \
    otherwise take the info from the base class. If `False` is provided, the \
    local token class are not registered as globals. Provide a module name to \
    register new local token classes to the same module.
    """
    symbol_class = Symbol
    base_symbols = SymbolRegistry(BaseSymbol)
    methods = method_registry

    _symbols: dict[str, Symbol] | MappingProxyType[str, Symbol]

    def __init__(self,
                 symbols: Grammar | None = None,
                 verbose: bool = False,
                 module: str | None = None) -> None:

        if isinstance(module, str) and module not in sys.modules:
            raise ValueError(f'module {module!r} not found in sys.modules')

        if symbols is None:
            self._symbols = {}
        elif isinstance(symbols, Grammar):
            self._symbols = symbols._symbols.copy()

        self._verbose = verbose
        self._module = module

    def __repr__(self) -> str:
        symbols = sorted(self.values(), key=lambda s: (s.is_special(), s))
        return f"{self.__class__.__name__}([{', '.join(repr(s.value) for s in symbols)}])"

    def __set_name__(self, owner: type[Any], name: str) -> None:
        if name != 'grammar':
            raise GrammarError("a Grammar instance can be set only to 'grammar' attribute")

    def __set__(self, instance: Any, value: Any) -> None:
        if getattr(instance, 'grammar', None) is not value:
            raise AttributeError(f"cannot change the grammar of {instance!r}")

    def __delete__(self, instance: Any) -> None:
        raise AttributeError(f"cannot delete the grammar of {instance!r}")

    def __getitem__(self, key: str, /) -> Symbol:
        return self._symbols[key]

    def get_symbol(self, symbol: str, /) -> Symbol:
        try:
            return self._symbols[symbol]
        except KeyError:
            pass

        if isinstance(symbol, Symbol):
            return symbol
        elif symbol in self.base_symbols:
            return self.base_symbols(symbol)
        raise ValueError(f" {symbol!r} is not defined")

    def __len__(self) -> int:
        return len(self._symbols)

    def __iter__(self) -> Iterator[Symbol]:
        return iter(self._symbols.values())

    def get_attrs(self, bp: int | tuple[int, int] = 0, **kwargs: Any) -> dict[str, Any]:
        """
        Checks and prepares attributes for token class registration/update.
        """
        for attr, value in kwargs.items():
            if isinstance(value, str) and value.isidentifier():
                if (func := self.methods.get(f"{attr}_{value}")) is not None:
                    kwargs[attr] = func
                elif attr in self.methods.names:
                    raise ValueError(f"{attr} method {value!r} does not exist!")

        if isinstance(bp, int):
            if bp > 0:
                kwargs['lbp'] = kwargs.pop('lbp', bp)
                kwargs['rbp'] = kwargs.pop('rbp', bp)
        elif isinstance(bp, tuple):
            if len(bp) != 2 or not isinstance(bp[0], int) or not isinstance(bp[1], int):
                raise ValueError("'bp' must be a tuple of 2 integers")
            if bp[0] > 0:
                kwargs['lbp'] = kwargs.pop('lbp', bp[0])
            if bp[1] > 0:
                kwargs['rbp'] = kwargs.pop('rbp', bp[1])

        if '__module__' not in kwargs and self._module:
            kwargs['__module__'] = self._module

        return kwargs

    def register(self, symbol: str, *,
                 bp: int | tuple[int, int] = 0,
                 name: type[Token] | str | None = None,
                 base: type[Token] | str | None = None,
                 **kwargs: Any) -> type[Token]:
        """
        Register a symbol in the grammar. If the symbol is a base symbol, registers a
        copy of the base symbol if no other argument is provided. Giving options and/or
        keyword arguments the new symbol will create a new token class from the selected
        base symbol.

        :param symbol: the identifier symbol for a new class or an existent token class.
        :param bp: the Pratt's binding power to assign to the symbol. This an integer or \
        2-tuple of integers that defaults to 0. Non-positive values are ignored and 'lbp' \
        and 'rbp' have precedence over this parameter.
        :param name: None for default, providing a name force the creation of a new \
        token class for the symbol.
        :param base: can be a token subclass or a base symbol available for the grammar. \
        If not provided, the base fallback to the base that matches '(symbol)', if the \
        token class is not passed with keyword arguments as 'token_class'.
        :param kwargs: attributes/methods for the new token class.
        """
        if isinstance(self._symbols, MappingProxyType):
            raise GrammarError(f'{self!r} is frozen')
        if symbol in self._symbols:
            raise GrammarError(f"symbol {symbol!r} is already registered")

        if name is not None:
            kwargs['name'] = name

        token_class: type[Token] | None = kwargs.pop('token_class', None)
        if token_class is not None:
            if base is not None:
                raise TypeError("cannot provide both 'token_class' and 'base' arguments")
        elif isinstance(base, type):
            assert issubclass(base, Token)
            token_class = base
        elif isinstance(base, SymbolEnum):
            token_class = base.token_class
        elif isinstance(base, str):
            token_class = self.base_symbols(base).token_class
        elif base is not None:
            raise TypeError(f"invalid type {type(base)!r} for 'cls' argument")
        elif isinstance(symbol, SymbolEnum):
            token_class = symbol.token_class
        elif symbol in self.base_symbols:
            token_class = self.base_symbols(symbol).token_class
        else:
            token_class = self.base_symbols('SYMBOL').token_class

        attrs = self.get_attrs(bp, **kwargs)

        symbol = self._symbols[symbol] = self.symbol_class(symbol, token_class, **attrs)
        self.__dict__.pop('pattern_info', None)
        if self._verbose:
            print(f"{symbol!r} registered with {symbol.token_class!r}")
        return symbol.token_class

    def bind(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) \
            -> Callable[[type[TK] | TokenMethodType[TK]], type[TK] | TokenMethodType[TK]]:
        """
        Parametrized decorator for binding a class or a function to a symbol. Applying to
        a function the first word of the name of the function is used to determine which \
        method to update on the token class.

        :param symbol: The identifier symbol for a new class or an existent token class.
        :param bp: The Pratt's binding power to assign to the symbol.
        :param kwargs: Optional attributes/methods for creating or updating the token class.
        """
        def decorator(obj: type[TK] | TokenMethodType[TK]) -> type[TK] | TokenMethodType[TK]:
            if isinstance(self._symbols, MappingProxyType):
                raise GrammarError(f'{self!r} is frozen')
            if module_name := getattr(obj, '__module__', None):
                kwargs['__module__'] = module_name

            if isinstance(obj, type):
                assert issubclass(obj, Token), obj
                if symbol in self._symbols:
                    raise GrammarError(f"a symbol {symbol!r} is already registered")

                attrs = self.get_attrs(bp, **kwargs)
                self._symbols[symbol] = Symbol(symbol, obj, **attrs)
                self.__dict__.pop('pattern_info', None)
                if self._verbose:
                    print(f"{obj!r} registered with symbol {symbol!r}")
                return obj

            elif callable(obj):
                method_name = obj.__name__.lstrip('_').partition('_')[0]
                if method_name in kwargs:
                    raise GrammarError(f"name {method_name!r} is also a keyword argument")
                kwargs[method_name] = obj

                if symbol not in self._symbols:
                    self.register(symbol, bp=bp, **kwargs)
                elif attrs := self.get_attrs(bp, **kwargs):
                    self._symbols[symbol].update(**attrs)
                return obj
            else:
                raise GrammarError(f"Cannot bind {obj!r} to {symbol!r}")

        return decorator

    def symbol(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *symbol* tokens with base *nud* and *led* (raise errors)."""
        kwargs['label'] = kwargs.get('label', 'symbol')
        return self.register(symbol, bp=bp, base='(symbol)', **kwargs)

    def literal(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *literal* tokens."""
        lbp = kwargs.pop('lbp', bp)
        return self.register(symbol, lbp=lbp, base='(literal)', **kwargs)

    def comment(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register a *comment* token."""
        return self.register(symbol, bp=bp, base='(comment)', **kwargs)

    def nullary(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *nullary* operators."""
        lbp = kwargs.pop('lbp', bp)
        kwargs['label'] = kwargs.get('label', 'nullary operator')
        return self.register(symbol, lbp=lbp, base='(symbol)', nud='nullary', **kwargs)

    def postfix(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *postfix* unary operators."""
        kwargs['label'] = kwargs.get('label', 'postfix operator')
        return self.register(symbol, bp=bp, base='(symbol)', led='postfix', **kwargs)

    def prefix(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *prefix* unary operators."""
        kwargs['label'] = kwargs.get('label', 'prefix operator')
        return self.register(symbol, bp=bp, base='(symbol)', nud='prefix', **kwargs)

    def infix(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *infix* binary operators."""
        kwargs['label'] = kwargs.get('label', 'infix operator')
        return self.register(symbol, bp=bp, base='(symbol)', led='infix', **kwargs)

    def infixr(self, symbol: str, *, bp: int | tuple[int, int] = 0, **kwargs: Any) -> type[Token]:
        """Shortcut to register *infixr* binary operators."""
        rbp = kwargs.pop('rbp', bp)
        lbp = kwargs.pop('lbp', rbp + 1)
        kwargs['label'] = kwargs.get('label', 'right infix operator')
        return self.register(symbol, lbp=lbp, rbp=rbp, base='(symbol)', led='infix', **kwargs)

    def unregister(self, symbol: str) -> None:
        """Unregister a symbol from the symbol table."""
        if isinstance(self._symbols, MappingProxyType):
            raise GrammarError(f"{self!r} is frozen")
        del self._symbols[symbol]
        self.__dict__.pop('pattern_info', None)

    def duplicate(self, symbol: str, new_symbol: str) -> None:
        """Registers an additional symbol for an already registered token class."""
        self.register(new_symbol, base=self._symbols[symbol])

    def extend(self, other: 'Grammar') -> None:
        if isinstance(self._symbols, MappingProxyType):
            raise GrammarError(f"{self!r} is frozen")
        self._symbols.update((k, v) for k, v in other.items() if k not in self._symbols)
        self.__dict__.pop('pattern_info', None)

    def get_tableview(self, *symbols: str, attrs: list[str] | None = None) -> str:
        """Display token attributes for a sequence of symbols, all tokens if argument is empty."""
        tokens = [self._symbols[x].token_class for x in symbols or self._symbols]
        if not attrs:
            attrs = ['symbol', '__module__', '__name__', 'lbp', 'rbp', 'nud', 'led']
        return get_tableview(tokens, *attrs)

    def freeze(self) -> None:
        """Freeze the grammar, preventing any further registration/update to symbols."""
        if isinstance(self._symbols, dict):
            self._symbols = MappingProxyType(self._symbols)

        for symbol in self._symbols.values():
            symbol.freeze()

    def check_symbols(self, *symbols: str) -> None:
        """Check grammar integrity."""
        for symbol in symbols or self._symbols:
            self._symbols[symbol].check()

    @cached_property
    def pattern_info(self) -> PatternInfo:
        groups: dict[str, str] = {}
        char_class: list[str] = []
        other: list[str] = []
        matchings: list[Symbol] = []

        self.check_symbols()
        for symbol in sorted(self.values(), key=regex_sort_key):
            if symbol.regex:
                if not symbol.regex_group:
                    if 'other' not in groups:
                        groups['other'] = ''
                        matchings.append(OTHER_SYMBOL)
                    if len(symbol) == 1 and not symbol.isalpha():
                        char_class.append(symbol.regex)
                    else:
                        other.append(symbol.regex)
                else:
                    matchings.append(symbol)
                    groups[symbol.regex_group] = symbol.regex

        if 'other' in groups:
            if char_class:
                other.append('[{}]'.format(''.join(char_class)))
            groups['other'] = r'(?P<other>{})'.format('|'.join(other))

        if 'space' not in groups:
            matchings.append(SKIP_SYMBOL)
            groups['space'] = r'(\s+)'
        if 'unknown' not in groups:
            groups['unknown'] = self.base_symbols.UNKNOWN.regex
            matchings.append(self.base_symbols.UNKNOWN)

        pattern = re.compile('|'.join(groups.values()))
        if self._verbose:
            print(f'Compiled pattern for {self!r}:\n{pattern.pattern}')

        return PatternInfo(pattern=pattern, matchings=matchings)


class SymbolTable(MutableMapping[str, Token]):
    """
    A dynamic symbol table of the objects defined when the AST is evaluated or processed.
    """
    _grammar: Grammar
    _scopes: list[dict[str, Token]]
    """Stack of dynamic symbol tables. The grammar symbols are the builtin scope."""

    def __init__(self, grammar: Grammar) -> None:
        self._grammar = grammar
        self._scopes = [{}]

    def __getitem__(self, symbol: str, /) -> Token:
        for scope in reversed(self._scopes):
            if symbol in scope:
                return scope[symbol]
        else:
            raise KeyError(symbol)

    def __len__(self) -> int:
        return len(self._scopes)

    def __iter__(self) -> Iterator[str]:
        return iter(self._scopes[-1])

    def __setitem__(self, symbol: str, token: Token) -> None:
        self._scopes[-1][symbol] = token

    def __delitem__(self, symbol: str) -> None:
        del self._scopes[-1][symbol]

    def get_type(self, symbol: str) -> type[Token]:
        for scope in reversed(self._scopes):
            if symbol in scope:
                return scope[symbol].__class__
        else:
            return self._grammar[symbol].token_class

    def push(self) -> None:
        self._scopes.append({})

    def pull(self) -> dict[str, Token] | None:
        if len(self._scopes) > 1:
            return self._scopes.pop()
        else:
            scope = self._scopes.pop(0)
            self._scopes.append({})
            return scope
