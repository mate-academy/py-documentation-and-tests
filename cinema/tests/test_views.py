from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from django.urls import reverse
from rest_framework_simplejwt.tokens import RefreshToken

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

        refresh = RefreshToken.for_user(self.user)
        self.token = refresh.access_token

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {self.token}"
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
        self.detail_url = reverse(
            "cinema:movie-detail",
            args=[self.movie1.id],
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

    def test_retrieve_movie(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.movie1.title)

    def test_authenticated_user_can_retrieve_movie(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_update_movie(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            "title": "Updated Movie",
            "description": "Updated description",
            "duration": 150,
            "genres": [self.genre.id],
            "actors": [self.actor.id],
        }

        response = self.client.put(self.detail_url, payload)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.movie1.refresh_from_db()
        self.assertEqual(self.movie1.title, "Updated Movie")

    def test_user_cannot_update_movie(self):
        payload = {
            "title": "Updated Movie",
            "description": "Updated description",
            "duration": 150,
        }

        response = self.client.put(
            self.detail_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_can_partial_update_movie(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            self.detail_url,
            {"title": "Partially Updated Movie"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.movie1.refresh_from_db()
        self.assertEqual(
            self.movie1.title,
            "Partially Updated Movie",
        )

    def test_user_cannot_partial_update_movie(self):
        response = self.client.patch(
            self.detail_url,
            {"title": "Unauthorized Update"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_can_delete_movie(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            Movie.objects.filter(id=self.movie1.id).exists()
        )

    def test_user_cannot_delete_movie(self):
        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            Movie.objects.filter(id=self.movie1.id).exists()
        )