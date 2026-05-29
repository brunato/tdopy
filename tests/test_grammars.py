import io
import unittest
from unittest.mock import patch

from tdopy.grammar import Grammar, GrammarError


class TestGrammars(unittest.TestCase):

    def test_assignment_to_class(self):
        my_symbol_table = Grammar()

        with self.assertRaises(GrammarError):
            class _MyParser:
                grammar_table = Grammar()

        class MyParser:
            grammar = Grammar()

    def test_verbose_static_table(self):
        grammar = Grammar(verbose=True, module=__name__)

        with patch('sys.stdout', new_callable=io.StringIO) as output:
            grammar.register('+', name='AddOperator')
            grammar.register('-')

        lines = output.getvalue().splitlines()
        self.assertIn("Symbol('+') registered with <class", lines[0])
        self.assertIn("test_grammars.AddOperator'>", lines[0])
        self.assertIn("Symbol('-') registered with <class", lines[1])
        self.assertIn("test_grammars._HyphenMinusToken'>", lines[1])

    def test_get_tableview(self):
        grammar = Grammar()
        grammar.register('+')
        grammar.register('-')

        lines = grammar.get_tableview().splitlines()

        self.assertEqual(len(lines), 7)
        self.assertIn('__name__', lines[1])
        self.assertIn("_PlusSignToken", lines[3])
        self.assertIn("_HyphenMinusToken", lines[5])

    def test_check_symbols(self):
        my_grammar = Grammar()
        my_grammar.register('+')
        my_grammar.register('-')
        self.assertIsNone(my_grammar.check_symbols('+'))


if __name__ == '__main__':
    unittest.main()
