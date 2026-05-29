# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

import tokenize
from collections.abc import Iterator
from os import PathLike
from pathlib import Path
from typing import TypeAlias, TYPE_CHECKING

from tdopy.token import Token
from tdopy.symbol import END_SYMBOL, OTHER_SYMBOL

if TYPE_CHECKING:
    from tdopy.parsers import Parser

SourceType: TypeAlias = int | str | bytes | PathLike[str] | PathLike[bytes]


def get_line_reader(source: SourceType) -> tuple[Iterator[str], PathLike[str] | None]:
    """Examines the argument and returns a line reader iterator and an optional filename."""
    if isinstance(source, str):
        return iter(source.splitlines()), None
    elif isinstance(source, (bytes, bytearray)):
        return map(lambda line: line.decode(), source.splitlines()), None
    else:
        filename: str | None = None

        def readline() -> Iterator[str]:
            nonlocal filename
            with tokenize.open(source) as fp:
                filename = fp.name
                for line in fp.readlines():
                    if isinstance(line, bytes):
                        yield line.decode()
                    else:
                        yield line

        return readline(), Path(filename) if filename else None


def regex_tokenizer(readline: Iterator[str],
                    parser: 'Parser',
                    line_track: dict[int, str] | None = None) -> Iterator[Token]:
    """
    Generator that produces tokens from a source string using a regular expression pattern.
    """
    grammar = parser.grammar
    pattern, matching = grammar.pattern_info
    root_symbol = grammar.get_symbol(grammar.base_symbols.ROOT)
    eol_symbol = grammar.get_symbol(grammar.base_symbols.EOL)
    process_eol = grammar.base_symbols.EOL in grammar

    if line_track is not None:
        line_track[0] = ''

    yield root_symbol.token_class(parser, '', (0, 0))

    end_pos = (0, 0)
    for row, line in enumerate(readline, start=1):
        end_pos = row, len(line)

        if line_track is not None:
            line_track[row] = line

        for m in pattern.finditer(line):
            string = m.group(0)

            symbol = matching[m.groups().index(string)]
            if symbol is OTHER_SYMBOL:
                try:
                    symbol = grammar[string]
                except KeyError:
                    raise SyntaxError("unknown symbol/name '{}'".format(string))

            yield symbol.token_class(parser, string, (row, m.span()[0]))

        if process_eol:
            yield eol_symbol.token_class(parser, '\n', end_pos)

    yield END_SYMBOL.token_class(parser, '', end_pos)  # end-of-file
