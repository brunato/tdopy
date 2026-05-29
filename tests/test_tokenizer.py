import unittest

from tdopy.symbol import END_SYMBOL, SKIP_SYMBOL
from tdopy.grammar import Grammar
from tdopy.parsers import Parser


class TokenizerTest(unittest.TestCase):

    def test_tokenizer(self):
        grammar = Grammar()
        grammar.register('(name)')
        grammar.register('(literal)')
        grammar.register('(space)')
        
        source = "9 0 8\tfoo 199\n'bar'"

        root_token = grammar.base_symbols('(root)').token_class
        literal_token = grammar.get('(literal)').token_class
        name_token = grammar.get('(name)').token_class
        space_token = grammar.get('(space)').token_class
        end_token = END_SYMBOL.token_class

        parser = Parser(source, grammar)
        tokenizer = parser.get_tokenizer(iter(source.splitlines()))
        result = list(tokenizer)
        expected = [
            root_token(parser, '', (0, 0)),
            literal_token(parser, '9', (1, 0)),
            space_token(parser, ' ', (1, 1)),
            literal_token(parser, '0', (1, 2)),
            space_token(parser, ' ', (1, 3)),
            literal_token(parser, '8', (1, 4)),
            space_token(parser, '\t', (1, 5)),
            name_token(parser, 'foo', (1, 6)),
            space_token(parser, ' ', (1, 9)),
            literal_token(parser, '199', (1, 10)),
            literal_token(parser, "'bar'", (2, 0)),
            end_token(parser, string='', start=(2, 4)),
        ]
        self.assertListEqual(result, expected)

    def test_skip_whitespaces_tokenizer(self):
        grammar = Grammar()
        grammar.register('(name)')
        grammar.register('(literal)')

        source = "9 0 8\tfoo 199\n'bar'"

        root_token = grammar.base_symbols('(root)').token_class
        literal_token = grammar.get('(literal)').token_class
        name_token = grammar.get('(name)').token_class
        end_token = END_SYMBOL.token_class
        skip_token = SKIP_SYMBOL.token_class

        parser = Parser(source, grammar)
        tokenizer = parser.get_tokenizer(iter(source.splitlines()))
        result = list(tokenizer)
        expected = [
            root_token(parser, '', (0, 0)),
            literal_token(parser, '9', (1, 0)),
            skip_token(parser, ' ', (1, 1)),
            literal_token(parser, '0', (1, 2)),
            skip_token(parser, ' ', (1, 3)),
            literal_token(parser, '8', (1, 4)),
            skip_token(parser, '\t', (1, 5)),
            name_token(parser, 'foo', (1, 6)),
            skip_token(parser, ' ', (1, 9)),
            literal_token(parser, '199', (1, 10)),
            literal_token(parser, "'bar'", (2, 0)),
            end_token(parser, string='', start=(2, 4)),
        ]
        self.assertListEqual(result, expected)

    def test_grammar_pattern(self):
        grammar = Grammar()

        grammar.register('(name)')
        grammar.register('(literal)')
        grammar.register('(space)')
        grammar.register('(')
        grammar.register(')')
        grammar.register('+')
        grammar.register('-')

        pattern = grammar.pattern_info.pattern
        self.assertEqual(
            pattern.pattern,
            r"""
            (?P<literal>\'[^\']*\'|"[^"]*"|(?:\d+|\.\d+)(?:\.\d*)?(?:[Ee][+-]?\d+)?)|
            (?P<other>[\(\)\+\-])|
            (?P<name>[^\d\W]\w*)|
            (?P<space>\s+)|(?P<unknown>\S)""".replace(' ', '').replace('\n', ''),
        )


if __name__ == '__main__':
    unittest.main()
