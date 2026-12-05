from django.test import TestCase
from django.urls import reverse

from .models import Game


class GamesPageTests(TestCase):
    def setUp(self):
        self.strategy_game = Game.objects.create(
            title="Castle Tactics",
            category="strategy",
            description="Plan each move to protect your castle.",
        )
        self.racing_game = Game.objects.create(
            title="Turbo Track",
            category="racing",
            description="Race around the track.",
        )

    def test_home_page_links_to_the_games_catalog(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, reverse("games"))

    def test_games_page_shows_mixed_catalog_by_default(self):
        response = self.client.get(reverse("games"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Games")
        self.assertContains(response, self.strategy_game.title)
        self.assertContains(response, self.racing_game.title)
        self.assertContains(response, "All games")
        self.assertContains(response, "Strategy")
        self.assertContains(response, "Racing")

    def test_category_filter_shows_only_matching_games(self):
        response = self.client.get(reverse("games"), {"category": "strategy"})

        self.assertContains(response, self.strategy_game.title)
        self.assertNotContains(response, self.racing_game.title)

    def test_search_matches_titles_and_preserves_category_filter(self):
        response = self.client.get(
            reverse("games"),
            {"category": "strategy", "q": "castle"},
        )

        self.assertContains(response, self.strategy_game.title)
        self.assertNotContains(response, self.racing_game.title)

    def test_search_with_no_matches_shows_empty_results_message(self):
        response = self.client.get(reverse("games"), {"q": "nonexistent"})

        self.assertContains(response, "No games found")
        self.assertNotContains(response, self.strategy_game.title)

    def test_invalid_category_falls_back_to_all_games(self):
        response = self.client.get(reverse("games"), {"category": "unknown"})

        self.assertContains(response, self.strategy_game.title)
        self.assertContains(response, self.racing_game.title)

    def test_racing_games_link_to_the_built_in_race(self):
        response = self.client.get(reverse("games"))

        self.assertContains(response, reverse("race", args=[self.racing_game.pk]))
        self.assertContains(response, "Race now")
        self.assertNotContains(response, reverse("race", args=[self.strategy_game.pk]))

    def test_race_page_uses_the_games_car_and_quiz_settings(self):
        self.racing_game.car_type = "road"
        self.racing_game.end_question = "What does downforce do?"
        self.racing_game.answer_a = "It increases grip."
        self.racing_game.save()

        response = self.client.get(reverse("race", args=[self.racing_game.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-car-type="road"')
        self.assertContains(response, "What does downforce do?")
        self.assertContains(response, "It increases grip.")
        self.assertContains(response, "Finish the race to answer")

    def test_non_racing_games_cannot_open_the_race_screen(self):
        response = self.client.get(reverse("race", args=[self.strategy_game.pk]))

        self.assertEqual(response.status_code, 404)
