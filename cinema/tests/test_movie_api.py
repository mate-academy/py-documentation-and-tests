import tempfile
import os

from PIL import Image
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from rest_framework.test import APIClient
from rest_framework import status

from cinema.models import Movie, MovieSession, CinemaHall, Genre, Actor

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
    cinema_hall = CinemaHall.objects.create(
        name="Blue", rows=20, seats_in_row=20
    )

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


class MovieViewSetTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = get_user_model().objects.create_superuser(
            "movies-admin@example.com", "test-password"
        )
        self.client.force_authenticate(user=self.admin)

        self.genre = sample_genre()
        self.actor = sample_actor()
        self.movie = sample_movie(title="Harry Potter")
        self.movie.genres.add(self.genre)
        self.movie.actors.add(self.actor)
        self.other_movie = sample_movie(title="Inception")

    def test_list_movies(self):
        response = self.client.get(MOVIE_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertCountEqual(
            [movie["id"] for movie in response.data],
            [self.movie.id, self.other_movie.id],
        )

    def test_filter_movies_by_title(self):
        response = self.client.get(MOVIE_URL, {"title": "potter"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [movie["id"] for movie in response.data], [self.movie.id]
        )

    def test_filter_movies_by_genres(self):
        other_genre = sample_genre(name="Comedy")
        self.movie.genres.add(other_genre)

        response = self.client.get(
            MOVIE_URL, {"genres": f"{self.genre.id},{other_genre.id}"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [movie["id"] for movie in response.data], [self.movie.id]
        )

    def test_filter_movies_by_actors(self):
        other_actor = sample_actor(first_name="Keanu", last_name="Reeves")

        response = self.client.get(
            MOVIE_URL, {"actors": f"{other_actor.id},{self.actor.id}"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [movie["id"] for movie in response.data], [self.movie.id]
        )

    def test_retrieve_movie(self):
        response = self.client.get(detail_url(self.movie.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.movie.id)
        self.assertEqual(response.data["title"], self.movie.title)
        self.assertEqual(response.data["genres"][0]["id"], self.genre.id)
        self.assertEqual(response.data["actors"][0]["id"], self.actor.id)

    def test_retrieve_missing_movie(self):
        movie_id = self.other_movie.id
        self.other_movie.delete()

        response = self.client.get(detail_url(movie_id))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_movie(self):
        payload = {
            "title": "Interstellar",
            "description": "A journey through space.",
            "duration": 169,
            "genres": [self.genre.id],
            "actors": [self.actor.id],
        }

        response = self.client.post(MOVIE_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(pk=response.data["id"])
        self.assertEqual(movie.title, payload["title"])
        self.assertEqual(movie.description, payload["description"])
        self.assertEqual(movie.duration, payload["duration"])
        self.assertEqual(list(movie.genres.all()), [self.genre])
        self.assertEqual(list(movie.actors.all()), [self.actor])

    def test_create_movie_with_invalid_duration(self):
        payload = {
            "title": "Invalid movie",
            "description": "A movie with an invalid duration.",
            "duration": "invalid",
            "genres": [self.genre.id],
            "actors": [self.actor.id],
        }

        response = self.client.post(MOVIE_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("duration", response.data)
        self.assertFalse(Movie.objects.filter(title=payload["title"]).exists())

    def test_regular_user_cannot_upload_image(self):
        user = get_user_model().objects.create_user(
            "movies-user@example.com", "test-password"
        )
        self.client.force_authenticate(user=user)

        response = self.client.post(
            image_upload_url(self.movie.id), {}, format="multipart"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_movie_not_allowed(self):
        response = self.client.put(
            detail_url(self.movie.id),
            {"title": "Updated title"},
            format="json",
        )

        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_partial_update_movie_not_allowed(self):
        response = self.client.patch(
            detail_url(self.movie.id),
            {"title": "Updated title"},
            format="json",
        )

        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_delete_movie_not_allowed(self):
        response = self.client.delete(detail_url(self.movie.id))

        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )
