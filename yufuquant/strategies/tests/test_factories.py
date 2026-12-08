import unittest

from faker.providers.lorem.en_US import Provider

from strategies.tests.factories import StrategyFactory


class StrategyFactoryNameTest(unittest.TestCase):
    def test_names_are_unique_past_the_faker_word_list(self):
        count = len(set(Provider.word_list)) + 1
        names = [StrategyFactory.build().name for _ in range(count)]
        self.assertEqual(len(set(names)), count)
