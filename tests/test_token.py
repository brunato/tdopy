import unittest
from textwrap import dedent

from tdopy.grammar import Grammar
from tdopy.parsers import InstantParser


class TokensTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        expr_grammar = Grammar(module=__name__)

        def evaluate_plus(self):
            return self[0].evaluate() + self[1].evaluate()

        expr_grammar.literal('(literal)')
        expr_grammar.symbol(')')
        expr_grammar.infix('+', bp=40, evaluate=evaluate_plus)
        expr_grammar.infix('-', bp=40)

        @expr_grammar.bind('-')
        def evaluate_minus(self):
            if len(self) == 1:
                return - self[0].evaluate()
            return self[0].evaluate() - self[1].evaluate()

        @expr_grammar.bind('-')
        def nud_minus(self):
            self[:] = self.parser.expression(rbp=70),
            return self

        @expr_grammar.bind('(', bp=90, label='expression group')
        def nud_group(self):
            self[:] = self.parser.expression(),
            self.parser.advance()
            self.append(self.parser.current())
            self[-1].expected(')')
            return self

        @expr_grammar.bind('(')
        def evaluate_group(self):
            return self[0].evaluate()

        class ExpressionParser(InstantParser):
            grammar = expr_grammar

        cls.parser = ExpressionParser

    def test_tree_representation(self):
        token = self.parser('10 + 6').parse()
        self.assertEqual(token.evaluate(), 16)
        result = dedent("""\
            └── '+' infix operator
                ├── 10 literal
                └── 6 literal
            """)
        self.assertEqual(token.tree(), result)

        token = self.parser('9 - (10 + 6)').parse()
        self.assertEqual(token.evaluate(), -7)
        result = dedent("""\
            └── '-' infix operator
                ├── 9 literal
                └── '(' expression group
                    ├── '+' infix operator
                    │   ├── 10 literal
                    │   └── 6 literal
                    └── ')' symbol
            """)
        self.assertEqual(token.tree(), result)

        token = self.parser('17 - 9 - (10 + 6)').parse()
        self.assertEqual(token.evaluate(), -8)
        result = dedent("""\
             └── '-' infix operator
                 ├── '-' infix operator
                 │   ├── 17 literal
                 │   └── 9 literal
                 └── '(' expression group
                     ├── '+' infix operator
                     │   ├── 10 literal
                     │   └── 6 literal
                     └── ')' symbol
            """)
        self.assertEqual(token.tree(), result)

        token = self.parser('((17 - 9) - (10 + 6) + 4)  ').parse()
        self.assertEqual(token.evaluate(), -4)
        result = dedent("""\
            └── '(' expression group
                ├── '+' infix operator
                │   ├── '-' infix operator
                │   │   ├── '(' expression group
                │   │   │   ├── '-' infix operator
                │   │   │   │   ├── 17 literal
                │   │   │   │   └── 9 literal
                │   │   │   └── ')' symbol
                │   │   └── '(' expression group
                │   │       ├── '+' infix operator
                │   │       │   ├── 10 literal
                │   │       │   └── 6 literal
                │   │       └── ')' symbol
                │   └── 4 literal
                └── ')' symbol
            """)
        self.assertEqual(token.tree(), result)

    def test_related_source_method(self):
        token = self.parser(' \n7  ').parse()
        self.assertEqual(token.source(), '7')

        token = self.parser('10 +  6').parse()
        self.assertEqual(token.source(), '10 +  6')

        token = self.parser('9 - (10 + 6)').parse()
        self.assertEqual(token.source(), '9 - (10 + 6)')

        token = self.parser('  17  - 9 - (10 + 6)').parse()
        self.assertEqual(token.source(), '17  - 9 - (10 + 6)')

        token = self.parser('((17 - 9) - \n(10 + 6) + 4)  ').parse()
        self.assertEqual(token.source(), '((17 - 9) - \n(10 + 6) + 4)')

    def test_iter_method(self):
        token = self.parser('9 + 7 - 5').parse()

        self.assertEqual(token.source(), '9 + 7 - 5')
        self.assertEqual(list(tk.source() for tk in token.iter()),
                         ['9', '9 + 7', '7', '9 + 7 - 5', '5'])
        self.assertEqual(list(tk.source() for tk in token.iter('(literal)')),
                         ['9', '7', '5'])
        self.assertEqual(list(tk.source() for tk in token.iter('(name)')), [])


if __name__ == '__main__':
    unittest.main()
