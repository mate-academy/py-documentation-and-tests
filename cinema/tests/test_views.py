from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from django.urls import reverse

from cinema.models import Movie, Genre, Actor


class MovieViewSetTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.admin = get_user_model().objects.create_superuser(
            email="admin@test.com",
            password="admin123",
        )

        self.user = get_user_model().objects.create_user(
            email="user@test.com",
            password="user123",
        )

        self.token = Token.objects.create(user=self.user)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}"
        )

        self.genre = Genre.objects.create(name="Action")
        self.genre2 = Genre.objects.create(name="Comedy")

        self.actor = Actor.objects.create(
            first_name="Tom",
            last_name="Cruise",
        )

        self.actor2 = Actor.objects.create(
            first_name="Brad",
            last_name="Pitt",
        )

        self.movie1 = Movie.objects.create(
            title="Mission Impossible",
            description="Action movie",
            duration=120,
        )

        self.movie2 = Movie.objects.create(
            title="Comedy Movie",
            description="Funny movie",
            duration=100,
        )

        self.movie1.genres.add(self.genre)
        self.movie2.genres.add(self.genre2)

        self.movie1.actors.add(self.actor)
        self.movie2.actors.add(self.actor2)

        self.list_url = reverse("cinema:movie-list")

    def test_list_movies(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_movies_by_title(self):
        response = self.client.get(
            self.list_url,
            {"title": "Mission"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["title"],
            "Mission Impossible",
        )

    def test_filter_movies_by_genre(self):
        response = self.client.get(
            self.list_url,
            {"genres": self.genre.id},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["title"],
            "Mission Impossible",
        )

    def test_filter_movies_by_actor(self):
        response = self.client.get(
            self.list_url,
            {"actors": self.actor.id},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]["title"],
            "Mission Impossible",
        )

    def test_filter_movies_by_multiple_genres(self):
        response = self.client.get(
            self.list_url,
            {"genres": f"{self.genre.id},{self.genre2.id}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_movies_by_multiple_actors(self):
        response = self.client.get(
            self.list_url,
            {"actors": f"{self.actor.id},{self.actor2.id}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_movies_by_title_and_genre(self):
        response = self.client.get(
            self.list_url,
            {
                "title": "Mission",
                "genres": self.genre.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_title_and_actor(self):
        response = self.client.get(
            self.list_url,
            {
                "title": "Mission",
                "actors": self.actor.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_without_results(self):
        response = self.client.get(
            self.list_url,
            {"title": "Nonexistent"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_authenticated_user_can_view_movies(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}"
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_authenticated_user_cannot_create_movie(self):
        response = self.client.post(self.list_url, {})

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_can_create_movie(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.list_url,
            {
                "title": "New Movie",
                "description": "New description",
                "duration": 90,
                "genres": [self.genre.id],
                "actors": [self.actor.id],
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_filter_movies_by_title_is_case_insensitive(self):
        response = self.client.get(
            self.list_url,
            {"title": "MISSION"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_genre_and_actor(self):
        response = self.client.get(
            self.list_url,
            {
                "genres": self.genre.id,
                "actors": self.actor.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_nonexistent_genre(self):
        response = self.client.get(
            self.list_url,
            {"genres": 99999},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_filter_movies_by_nonexistent_actor(self):
        response = self.client.get(
            self.list_url,
            {"actors": 99999},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_filter_movies_by_multiple_filters_without_matches(self):
        response = self.client.get(
            self.list_url,
            {
                "title": "Mission",
                "genres": self.genre2.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)
