from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from .models import Game


def games(request):
    selected_category = request.GET.get("category", "")
    query = request.GET.get("q", "").strip()
    valid_categories = {value for value, _label in Game.CATEGORY_CHOICES}
    if selected_category not in valid_categories:
        selected_category = ""

    game_list = Game.objects.all()
    if selected_category:
        game_list = game_list.filter(category=selected_category)
    if query:
        game_list = game_list.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )

    return render(request, "games.html", {
        "games": game_list,
        "categories": Game.CATEGORY_CHOICES,
        "selected_category": selected_category,
        "query": query,
    })


def letter_sounds(request):
    return render(request, "letter_sounds.html")


def race(request, game_id, return_url=None, return_label="Back to games"):
    game = get_object_or_404(Game, pk=game_id, category="racing")
    answers = [
        {"letter": letter, "text": getattr(game, f"answer_{letter}")}
        for letter in ("a", "b", "c", "d")
    ]
    return render(request, "racing_game.html", {
        "game": game,
        "answers": answers,
        "return_url": return_url or reverse("games"),
        "return_label": return_label,
        "return_to_class": return_url is not None,
    })