import tempfile
import os

from PIL import Image
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from rest_framework.test import APIClient
from rest_framework import status

from cinema.models import Movie, MovieSession, CinemaHall, Genre, Actor
from cinema.serializers import (
    MovieDetailSerializer,
    MovieListSerializer,
    MovieSerializer,
)

MOVIE_URL = reverse("cinema:movie-list")
MOVIE_SESSION_URL = reverse("cinema:moviesession-list")


def sample_movie(**params):
    defaults = {
        "title": "Sample movie",
        "description": "Sample description",
        "duration": 90,
    }
    defaults.update(params)

    return Movie.objects.create(**defaults)


def sample_genre(**params):
    defaults = {
        "name": "Drama",
    }
    defaults.update(params)

    return Genre.objects.create(**defaults)


def sample_actor(**params):
    defaults = {"first_name": "George", "last_name": "Clooney"}
    defaults.update(params)

    return Actor.objects.create(**defaults)


def sample_movie_session(**params):
    cinema_hall = CinemaHall.objects.create(name="Blue", rows=20, seats_in_row=20)

    defaults = {
        "show_time": "2022-06-02 14:00:00",
        "movie": None,
        "cinema_hall": cinema_hall,
    }
    defaults.update(params)

    return MovieSession.objects.create(**defaults)


def image_upload_url(movie_id):
    """Return URL for recipe image upload"""
    return reverse("cinema:movie-upload-image", args=[movie_id])


def detail_url(movie_id):
    return reverse("cinema:movie-detail", args=[movie_id])


class MovieViewSetTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            "user@myproject.com", "password"
        )
        self.admin = get_user_model().objects.create_superuser(
            "admin@myproject.com", "password"
        )
        self.client.force_authenticate(self.user)

        self.drama = sample_genre(name="Drama")
        self.comedy = sample_genre(name="Comedy")
        self.actor = sample_actor()
        self.other_actor = sample_actor(first_name="Meryl", last_name="Streep")
        self.movie = sample_movie(title="Alpha movie")
        self.movie.genres.add(self.drama)
        self.movie.actors.add(self.actor)
        self.other_movie = sample_movie(title="Beta movie")
        self.other_movie.genres.add(self.comedy)
        self.other_movie.actors.add(self.other_actor)

    def test_list_movies(self):
        res = self.client.get(MOVIE_URL)
        movies = Movie.objects.all()
        serializer = MovieListSerializer(movies, many=True)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(serializer.data, res.data)

    def test_retrieve_movie(self):
        res = self.client.get(detail_url(self.movie.id))
        serializer = MovieDetailSerializer(self.movie)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(serializer.data, res.data)

    def test_update_movie_as_admin(self):
        self.client.force_authenticate(self.admin)
        payload = {
            "title": "Updated movie",
            "description": self.movie.description,
            "duration": self.movie.duration,
            "genres": [self.drama.id],
            "actors": [self.actor.id],
        }

        res = self.client.put(detail_url(self.movie.id), payload, format="json")
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(self.movie.title, payload["title"])
        self.assertEqual(res.data, MovieSerializer(self.movie).data)

    def test_regular_user_cannot_update_movie(self):
        res = self.client.put(
            detail_url(self.movie.id),
            {
                "title": "Forbidden update",
                "description": self.movie.description,
                "duration": self.movie.duration,
                "genres": [self.drama.id],
                "actors": [self.actor.id],
            },
            format="json",
        )
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.movie.title, "Alpha movie")

    def test_unauthenticated_user_cannot_update_movie(self):
        self.client.force_authenticate(user=None)
        res = self.client.put(
            detail_url(self.movie.id),
            {
                "title": "Unauthenticated update",
                "description": self.movie.description,
                "duration": self.movie.duration,
                "genres": [self.drama.id],
                "actors": [self.actor.id],
            },
            format="json",
        )
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.movie.title, "Alpha movie")

    def test_partial_update_movie_as_admin(self):
        self.client.force_authenticate(self.admin)
        res = self.client.patch(
            detail_url(self.movie.id),
            {"title": "Patched movie"},
            format="json",
        )
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(self.movie.title, "Patched movie")
        self.assertEqual(res.data, MovieSerializer(self.movie).data)

    def test_regular_user_cannot_partially_update_movie(self):
        res = self.client.patch(
            detail_url(self.movie.id),
            {"title": "Forbidden patch"},
            format="json",
        )
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.movie.title, "Alpha movie")

    def test_unauthenticated_user_cannot_partially_update_movie(self):
        self.client.force_authenticate(user=None)
        res = self.client.patch(
            detail_url(self.movie.id),
            {"title": "Unauthenticated patch"},
            format="json",
        )
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.movie.title, "Alpha movie")

    def test_delete_movie_as_admin(self):
        self.client.force_authenticate(self.admin)
        res = self.client.delete(detail_url(self.movie.id))

        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Movie.objects.filter(id=self.movie.id).exists())

    def test_regular_user_cannot_delete_movie(self):
        res = self.client.delete(detail_url(self.movie.id))

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Movie.objects.filter(id=self.movie.id).exists())

    def test_unauthenticated_user_cannot_delete_movie(self):
        self.client.force_authenticate(user=None)
        res = self.client.delete(detail_url(self.movie.id))

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Movie.objects.filter(id=self.movie.id).exists())

    def test_filter_movies_by_title(self):
        res = self.client.get(MOVIE_URL, {"title": "alpha"})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([movie["id"] for movie in res.data], [self.movie.id])

    def test_filter_movies_by_genres(self):
        res = self.client.get(MOVIE_URL, {"genres": str(self.drama.id)})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([movie["id"] for movie in res.data], [self.movie.id])

    def test_filter_movies_by_actors(self):
        res = self.client.get(MOVIE_URL, {"actors": str(self.actor.id)})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([movie["id"] for movie in res.data], [self.movie.id])

    def test_filter_movies_by_genres_and_actors(self):
        res = self.client.get(
            MOVIE_URL,
            {"genres": str(self.drama.id), "actors": str(self.actor.id)},
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([movie["id"] for movie in res.data], [self.movie.id])

    def test_create_movie_as_admin(self):
        self.client.force_authenticate(self.admin)
        payload = {
            "title": "New movie",
            "description": "A new movie description",
            "duration": 100,
            "genres": [self.drama.id],
            "actors": [self.actor.id],
        }

        res = self.client.post(MOVIE_URL, payload, format="json")
        movie = Movie.objects.get(title=payload["title"])

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data, MovieSerializer(movie).data)

    def test_regular_user_cannot_create_movie(self):
        res = self.client.post(
            MOVIE_URL,
            {
                "title": "Forbidden movie",
                "description": "A movie description",
                "duration": 100,
                "genres": [],
                "actors": [],
            },
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Movie.objects.filter(title="Forbidden movie").exists())

    def test_unauthenticated_user_cannot_list_movies(self):
        self.client.force_authenticate(user=None)

        res = self.client.get(MOVIE_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class MovieImageUploadTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_superuser(
            "admin@myproject.com", "password"
        )
        self.client.force_authenticate(self.user)
        self.movie = sample_movie()
        self.genre = sample_genre()
        self.actor = sample_actor()
        self.movie_session = sample_movie_session(movie=self.movie)

    def tearDown(self):
        self.movie.image.delete()

    def test_upload_image_to_movie(self):
        """Test uploading an image to movie"""
        url = image_upload_url(self.movie.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            res = self.client.post(url, {"image": ntf}, format="multipart")
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("image", res.data)
        self.assertTrue(os.path.exists(self.movie.image.path))

    def test_upload_image_bad_request(self):
        """Test uploading an invalid image"""
        url = image_upload_url(self.movie.id)
        res = self.client.post(url, {"image": "not image"}, format="multipart")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_image_to_movie_list(self):
        url = MOVIE_URL
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            res = self.client.post(
                url,
                {
                    "title": "Title",
                    "description": "Description",
                    "duration": 90,
                    "genres": [1],
                    "actors": [1],
                    "image": ntf,
                },
                format="multipart",
            )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(title="Title")
        self.assertFalse(movie.image)

    def test_image_url_is_shown_on_movie_detail(self):
        url = image_upload_url(self.movie.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(detail_url(self.movie.id))

        self.assertIn("image", res.data)

    def test_image_url_is_shown_on_movie_list(self):
        url = image_upload_url(self.movie.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(MOVIE_URL)

        self.assertIn("image", res.data[0].keys())

    def test_image_url_is_shown_on_movie_session_detail(self):
        url = image_upload_url(self.movie.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(MOVIE_SESSION_URL)

        self.assertIn("movie_image", res.data[0].keys())
