# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

from collections.abc import Iterator
from functools import cached_property
from os import PathLike
from pathlib import Path
from typing import Any

from tdopy.exceptions import ParserError
from tdopy.token import Token
from tdopy.symbol import END_SYMBOL, SKIP_SYMBOL
from tdopy.grammar import Grammar
from tdopy.tokenizer import SourceType, get_line_reader, regex_tokenizer


class Parser:
    """
    An implementation of the Top-Down Operator Precedence algorithm (Vaughan R. Pratt, 1973).
    Refer to the original publication for a detailed description: https://tdop.github.io/ .
    This class should not be used for deriving concrete parsers.

    :param source: the input source text.
    :param grammar: the grammar to use.
    :param context: must be a *ContextParser* or a StaticTable or another object \
    that provide a static table for parsing.
    :param verbose: if `True` the parsed source will be printed.
    :param errors: to track errors during parsing with exception handling.
    """
    path: PathLike[str] | None = None
    """The filepath of the source data if any, otherwise `None`."""

    root: Token | None = None
    """The root of the AST after parsing, otherwise `None`."""

    exc: Exception | None = None
    """The exception raised by during parsing, otherwise `None`."""

    _current: Token
    _next: Token
    """The current and the next token produced by the tokenizer generator."""

    @cached_property
    def grammar(self) -> Grammar:
        return self._grammar

    def __init__(self,
                 source: SourceType,
                 grammar: Grammar,
                 context: Any = None,
                 errors: list[tuple[Token, Exception]] | None = None,
                 verbose: bool = False) -> None:

        readline, filepath = get_line_reader(source)
        self.context = context
        self.filepath = Path(filepath) if filepath else None
        self.verbose = verbose
        self.errors = errors

        self._grammar = grammar
        self._lines: dict[int, str] = {}
        self._tokenizer = self.get_tokenizer(readline)

    def __repr__(self) -> str:
        if self.root is not None:
            return f"<{self.__class__.__name__} ast={self.root!r}>"
        if isinstance(self.filepath, Path):
            return f"<{self.__class__.__name__} path={self.filepath.name!r:.32}>"
        return f"<{self.__class__.__name__} id={hex(id(self))}>"

    def parse(self) -> Token:
        """
        Parse the source file. The string is saved as ast attribute
        and returned. A Parsing error  raised but .
        """
        root = self._next = next(self._tokenizer)
        root.parse_value()
        self.advance()

        try:
            self.root = root.nud()
        except Exception as exc:
            self.exc = exc
            self.root = None
            raise
        else:
            self._next.expected(END_SYMBOL)
            return self.root

    def current(self) -> Token:
        """Returns the pos token."""
        try:
            return self._current
        except AttributeError:
            raise ParserError("parser is not started") from None

    def next(self) -> Token:
        """Returns the next token."""
        try:
            return self._next
        except AttributeError:
            raise ParserError("parser is not started") from None

    def expression(self, rbp: int | None = 0) -> Token:
        """
        Pratt's function for parsing an expression. It calls token.nud() and then advances
        until the right binding power is less the left binding power of the next
        token, invoking the led() method on the following token.

        :param rbp: right binding power for the expression.
        :return: left token.
        """
        self.advance()
        if rbp is None:
            rbp = self._current.rbp

        left = self._current.nud()
        while rbp < self._next.lbp:
            self.advance()
            left = self._current.led(left)
        return left

    def advance(self, *symbols: str) -> Token:
        """
        Advance to next token, if the tokenizer is already exhausted raise an exception.

        :param symbols: Optional expected symbols for the next token. If the next token \
        symbol differs an exception is raised.
        :return: A token instance.
        """
        if symbols:
            self._next.expected(*symbols)

        for token in self._tokenizer:
            if token.symbol is SKIP_SYMBOL:
                continue
            self._current, self._next = self._next, token
            break
        else:
            if self._next.symbol is not END_SYMBOL:
                self._next = END_SYMBOL.token_class(self, '', self._next.end)
            return self._next

        self._next.parse_value()
        return self._current

    def consume(self, *symbols: str) -> str:
        """Consumes tokens until a symbol is found. Returns the consumed string."""
        string = ''
        for token in self._tokenizer:
            if token.symbol is END_SYMBOL:
                self._next = token
                break
            string += token.string
            if token.symbol in symbols:
                return string
        return string

    def get_tokenizer(self, readline: Iterator[str]) -> Iterator[Token]:
        """Returns a tokenizer."""
        return regex_tokenizer(
            readline=readline,
            parser=self,
            line_track=self._lines if self.filepath is None else None,
        )

    def get_lines(self, line_numbers: list[int]) -> list[str]:
        """Retrieve source lines corresponding to line numbers."""
        if self._lines:
            return [self._lines[n] for n in line_numbers]
        elif not isinstance(self.filepath, Path):
            return []

        lines: list[str] = []
        with self.filepath.open() as fp:
            count = seen = 0
            for line in fp:
                count += 1
                if count in line_numbers:
                    seen += 1
                    lines[count] = line
                    if seen == len(line_numbers):
                        break
        return lines


class ContextParser:
    """
    A parser type that defines a common context for more parsed sources.
    """
    @property
    def grammar(self) -> Grammar:
        raise NotImplementedError(f'{self.__class__.__name__} does not implement grammar')

    def __init_subclass__(cls, **kwargs: Any) -> None:
        if not isinstance(cls.grammar, Grammar) and cls.grammar is not ContextParser.grammar:
            raise TypeError(f"attribute 'grammar' is not a {Grammar!r} instance")

    def parse(self, source: SourceType, *,
              verbose: bool = False,
              errors: list[tuple[Token, Exception]] | None = None) -> Token:
        parser = Parser(
            source=source,
            grammar=self.grammar,
            context=self,
            errors=errors,
            verbose=verbose,
        )
        return parser.parse()


class InstantParser(Parser):
    """
    A parser type for parsing a single source file or string.
    """
    @property
    def grammar(self) -> Grammar:
        raise NotImplementedError(f'{self.__class__.__name__} does not implement grammar')

    def __init_subclass__(cls, **kwargs: Any) -> None:
        if not isinstance(cls.grammar, Grammar) and cls.grammar is not Parser.grammar:
            raise NotImplementedError(f"attribute 'grammar' is not a {Grammar!r} instance")

    def __init__(self, source: SourceType, *,
                 context: Any = None,
                 verbose: bool = False,
                 errors: list[tuple[Token, Exception]] | None = None) -> None:
        super().__init__(
            source=source,
            grammar=self.grammar,
            context=context,
            verbose=verbose,
            errors=errors,
        )


def parse(source: SourceType,
          grammar: Grammar, *,
          context: Any = None,
          verbose: bool = False,
          errors: list[tuple[Token, Exception]] | None = None,
          parser_class: type[Parser] = Parser) -> Token:
    """
    Parses a source using a specific symbol table and returns the root of the parsed AST.

    :param source: source text or text resource to parse.
    :param grammar: the grammar to use.
    :param context: optional context to bind to the parsed AST.
    :param verbose: optional verbose output during parsing.
    :param errors: to track errors during parsing with exception handling.
    :param parser_class: the parser class to use.
    """
    parser = parser_class(
        source=source,
        grammar=grammar,
        context=context,
        verbose=verbose,
        errors=errors,
    )
    root_token = parser.expression()
    parser.next().expected(END_SYMBOL)
    return root_token
