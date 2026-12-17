import unittest

from scripts.cities import search


class CitySearchTests(unittest.TestCase):
    def test_aliases_and_ranking(self):
        for name in ('Москва', 'Moscow', 'mosc'):
            place = search(name)[0]
            self.assertEqual(place['id'], 524901)
            self.assertEqual(place['timezone'], 'Europe/Moscow')
            self.assertAlmostEqual(place['lat'], 55.75, places=2)
            self.assertAlmostEqual(place['lon'], 37.62, places=2)

    def test_separators_and_accents(self):
        self.assertEqual(search('санкт петербург')[0]['id'], 498817)
        self.assertEqual(search('sao paulo')[0], search('São Paulo')[0])
        self.assertEqual(search('Тромсе')[0]['name'], 'Tromsø')

    def test_climate(self):
        for name, code in [('Москва', 'Dfb'), ('London', 'Cfb'), ('Sydney', 'Cfa'),
                           ('Tromsø', 'Dfc'), ('Dubai', 'BWh'), ('Singapore', 'Af')]:
            self.assertEqual(search(name)[0]['climate'], code)

    def test_literal_and_bounded(self):
        for term in (' ', '%', '_', "' OR 1=1 --"):
            self.assertEqual(search(term), [])
        self.assertEqual(len(search('a')), 20)
