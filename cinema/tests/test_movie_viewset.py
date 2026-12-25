import os
import tempfile

from PIL import Image

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from cinema.models import Actor, Genre, Movie
from cinema.serializers import MovieDetailSerializer, MovieListSerializer

MOVIE_URL = reverse("cinema:movie-list")


def detail_url(movie_id):
    return reverse("cinema:movie-detail", args=[movie_id])


def sample_movie(**params):
    defaults = {"title": "Movie", "description": "Text", "duration": 90}
    defaults.update(params)

    return Movie.objects.create(**defaults)


class BaseMovieTests(TestCase):
    def setUp(self):
        cache.clear()  # reset throttling counters
        self.client = APIClient()

    def tearDown(self):
        cache.clear()


class UnauthenticatedMovieTests(BaseMovieTests):
    def test_auth_required(self):
        res = self.client.get(MOVIE_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedMovieTests(BaseMovieTests):
    def setUp(self):
        super().setUp()
        user = get_user_model().objects.create_user("user@test.com", "pass123")
        self.client.force_authenticate(user)

        self.drama = Genre.objects.create(name="Drama")
        self.actor = Actor.objects.create(first_name="Tom", last_name="Hardy")
        self.first = sample_movie(title="Alien")
        self.second = sample_movie(title="Heat")
        self.first.genres.add(self.drama)
        self.first.actors.add(self.actor)

    def assert_only_first(self, params):
        res = self.client.get(MOVIE_URL, params)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([movie["id"] for movie in res.data], [self.first.id])

    def test_list_movies(self):
        res = self.client.get(MOVIE_URL)
        serializer = MovieListSerializer(Movie.objects.all(), many=True)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_filter_by_title(self):
        self.assert_only_first({"title": "ali"})

    def test_filter_by_genres(self):
        self.assert_only_first({"genres": str(self.drama.id)})

    def test_filter_by_actors(self):
        self.assert_only_first({"actors": str(self.actor.id)})

    def test_retrieve_movie(self):
        res = self.client.get(detail_url(self.first.id))
        serializer = MovieDetailSerializer(self.first)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_retrieve_missing_movie(self):
        res = self.client.get(detail_url(9999))

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_movie_forbidden(self):
        payload = {"title": "New", "description": "Text", "duration": 90}
        res = self.client.post(MOVIE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_upload_image_forbidden(self):
        url = reverse("cinema:movie-upload-image", args=[self.first.id])
        res = self.client.post(url, {}, format="multipart")

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminMovieTests(BaseMovieTests):
    def setUp(self):
        super().setUp()
        admin = get_user_model().objects.create_superuser(
            "admin@test.com", "pass123"
        )
        self.client.force_authenticate(admin)

    def test_create_movie(self):
        genre = Genre.objects.create(name="Drama")
        actor = Actor.objects.create(first_name="Tom", last_name="Hardy")
        payload = {
            "title": "New",
            "description": "Text",
            "duration": 100,
            "genres": [genre.id],
            "actors": [actor.id],
        }

        res = self.client.post(MOVIE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(id=res.data["id"])
        self.assertEqual(movie.title, payload["title"])
        self.assertEqual(list(movie.genres.all()), [genre])
        self.assertEqual(list(movie.actors.all()), [actor])

    def test_create_invalid_movie(self):
        res = self.client.post(MOVIE_URL, {"title": ""})

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_and_delete_not_allowed(self):
        url = detail_url(sample_movie().id)

        for method in (self.client.put, self.client.patch, self.client.delete):
            res = method(url)

            self.assertEqual(
                res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
            )

    def test_upload_image(self):
        movie = sample_movie()
        url = reverse("cinema:movie-upload-image", args=[movie.id])

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image_file:
            Image.new("RGB", (10, 10)).save(image_file, format="JPEG")
            image_file.seek(0)
            res = self.client.post(
                url, {"image": image_file}, format="multipart"
            )

        movie.refresh_from_db()
        self.addCleanup(movie.image.delete, save=False)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("image", res.data)
        self.assertTrue(os.path.exists(movie.image.path))
