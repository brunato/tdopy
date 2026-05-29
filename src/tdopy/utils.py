# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

import re
import sys
from collections.abc import Callable, Sequence
from functools import wraps
from io import StringIO
from itertools import chain
from operator import attrgetter
from textwrap import indent
from typing import Any, cast, TypeVar

FT = TypeVar('FT', bound=Callable[..., Any])


def logged(func: Callable[..., Any] | None = None, *,
           verbosity: int = 1,
           debug: bool = False,
           logger: Callable[..., None] | None = None,
           symbols: Sequence[str] = (),
           starts: Sequence[tuple[int, int]] = ()) -> Callable[[FT], FT]:
    """
    Parametrized decorator that logs the decorated function calls. Used
    for debugging parsers and tokens during development or debugging of
    a grammar. This can also be used as a simple decorator.

    :param func: Function to decorate or None.
    :param verbosity: the verbosity level. For default function name, \
    arguments and return values are logged. With more verbosity level \
    further information is logged for tokens, simbol tables and parsers.
    :param debug: if True, activates the debugger before the logged function call.
    :param logger: use the provided logger instead of print() function.
    :param symbols: if provided the logging/debug is activated only for tokens \
    that match one of the given symbols.
    :param starts: if provided the logging/debug is activated only for tokens \
    that match one of the given start positions in the source.
    """
    if logger is None:
        logger = print

    def logger_decorator(_func: FT) -> FT:
        func_name = _func.__name__

        @wraps(_func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            from tdopy.token import Token

            token = args[0] if args and isinstance(args[0], Token) else None
            if token is not None:
                if symbols and token.symbol not in symbols or \
                        starts and token.start not in starts:
                    return _func(*args, **kwargs)

            args_repr = get_args_repr(*args, **kwargs)
            logger(f"{func_name}({args_repr}) ....")

            if debug:
                breakpoint()

            if logger is print:
                result = _func(*args, **kwargs)
            else:
                # Catch the output produced by the function call redirect to logger function
                stdout, sys.stdout = sys.stdout, StringIO()
                try:
                    result = _func(*args, **kwargs)
                    logger(sys.stdout.getvalue())
                finally:
                    sys.stdout.close()
                    sys.stdout = stdout

            if verbosity > 1 and token is not None:
                logger(f"  AST: {indent(token.tree(), prefix=' ' * 7).lstrip()}")

            logger(f"{func_name}({args_repr}) --> {result!r:.200}")

            if debug:
                breakpoint()
            return result

        return cast(FT, wrapper)

    if callable(func):
        return logger_decorator(func)
    return logger_decorator


def get_treeview(node: object, prefix: str = '', is_tail: bool = True) -> str:
    """Returns a compact representation string of a node and its descendants."""
    line = prefix + ("└── " if is_tail else "├── ") + str(node) + "\n"
    suffix = "    " if is_tail else "│   "

    if not isinstance(node, Sequence):
        return line

    children = list(node)
    if not children:
        return line

    *children, last = children
    for child in children:
        line += get_treeview(child, prefix + suffix, False)
    line += get_treeview(last, prefix + suffix, True)
    return line


def get_tableview(items: list[Any], *attrs: str) -> str:
    """Returns a tableview representation of a set of attributes of one or more items."""
    def to_str(item: Any) -> str:
        if callable(item):
            return str(item.__name__)
        return str(item)

    getters = [attrgetter(x) for x in attrs]
    widths = [max(4, len(a)) for a in attrs]
    for obj in items:
        for n in range(len(attrs)):
            widths[n] = max(widths[n], len(to_str(getters[n](obj))))

    separator = '+-' + '-+-'.join('-' * n for n in widths) + '-+'
    fmt = '| ' + ' | '.join(f"{{:>{x}}}" for x in widths) + ' |'

    lines = [separator, fmt.format(*attrs), separator.replace('-', '=')]
    for obj in items:
        lines.append(fmt.format(*[to_str(getters[n](obj)) for n in range(len(attrs))]))
        lines.append(separator)
    return '\n'.join(lines)


def unescape(string_literal: str) -> str:
    return string_literal[1:-1].replace("\\'", "'").replace('\\"', '"')


def get_article(word: str) -> str:
    if not word:
        return ''
    word = word.lower()
    if len(word) == 1:
        return 'an' if word[0] in 'aeioufhlmnsr' else 'a'
    if word.startswith(('un', 'on')):
        return 'a'
    if word[0].lower() in 'aeiou':
        return 'an'
    if word.startswith(('hou', 'hon')):
        return 'an'
    return 'a'


def get_args_repr(*args: Any, **kwargs: Any) -> str:
    """Returns a string representation of the given arguments."""
    return ','.join(chain(
        (repr(arg) for arg in args), (f'{k}={v!r}' for k, v in kwargs.items())
    ))


def get_underline(line: str, start: int = 0, end: int | None = None) -> str:
    """Get an underline for the given line to highlight a part."""
    diff = 1 if end is None else (end - start)
    return '~' * start + '^' * diff + '~' * (len(line) - diff)


def shorten(s: str, maxlen: int, suffix: str = '..', collapse: bool = True) -> str:
    """Returns a string that is a shortened version of the given one."""
    if collapse:
        s = re.sub(r'\s+', ' ', s.strip())
    if len(s) < maxlen:
        return s
    return s[:maxlen - len(suffix)] + suffix
