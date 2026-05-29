# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

class GrammarError(Exception):
    """An error related with the usage of a Grammar object."""


class ParserError(Exception):
    """Generic parser error."""


class ExpressionError(SyntaxError):
    """
    A syntax error that is intercepted to activate a recovery procedure if possible.
    It's generated automatically if the parser is set for collecting errors, but it
    can be used to explicitly invoke a fallback.
    """
