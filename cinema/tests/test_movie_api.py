import tempfile
import os

from PIL import Image
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from rest_framework.test import APIClient, APITestCase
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


class UnauthenticatedMovieAPITests(APITestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required(self):
        response = self.client.get(MOVIE_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UserAuthenticatedMovieAPITests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="user@test.com", password="password"
        )
        self.client.force_authenticate(self.user)
        self.movie = sample_movie()
        self.genre = sample_genre()
        self.actor = sample_actor()

    def test_movie_list(self):
        response = self.client.get(MOVIE_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["title"], self.movie.title)

    def test_movie_list_filter_by_actor(self):
        movie = sample_movie(title="Filter Test")
        movie.actors.add(self.actor)
        filter_url = f"{MOVIE_URL}?actors={self.actor.pk}"
        response = self.client.get(filter_url)

        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["title"], movie.title)

    def test_movie_list_filter_by_genre(self):
        movie = sample_movie(title="Filter Test")
        movie.genres.add(self.genre)
        filter_url = f"{MOVIE_URL}?genres={self.genre.pk}"
        response = self.client.get(filter_url)

        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["title"], movie.title)

    def test_movie_list_filter_by_title(self):
        movie = sample_movie(title="Filter Test")
        filter_url = f"{MOVIE_URL}?title=Filter Test"
        response = self.client.get(filter_url)

        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["title"], movie.title)

    def test_movie_list_filter_by_title_partial(self):
        movie = sample_movie(title="Filter Test")
        filter_url = f"{MOVIE_URL}?title=lte"
        response = self.client.get(filter_url)

        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["title"], movie.title)

    def test_movie_detail(self):
        response = self.client.get(detail_url(self.movie.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["id"], self.movie.pk)
        self.assertEqual(response.json()["title"], self.movie.title)

    def test_movie_create_forbidden(self):
        response = self.client.post(
            MOVIE_URL,
            {
                "title": "Title",
                "description": "Description",
                "duration": 90,
                "genres": [self.genre.pk],
                "actors": [self.actor.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Movie.objects.count(), 1)

    def test_movie_update_forbidden(self):
        response = self.client.patch(
            detail_url(self.movie.pk),
            {
                "id": 1,
                "title": "Title",
                "description": "Description",
                "duration": 90,
                "genres": [self.genre.pk],
                "actors": [self.actor.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_movie_partial_update_forbidden(self):
        response = self.client.patch(
            detail_url(self.movie.pk),
            {
                "id": 1,
                "genres": [self.genre.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_movie_delete_forbidden(self):
        response = self.client.delete(detail_url(self.movie.pk))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AdminAuthenticatedMovieAPITests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_superuser(
            email="admin@test.com", password="password"
        )
        self.client.force_authenticate(self.user)
        self.movie = sample_movie()
        self.genre = sample_genre()
        self.actor = sample_actor()

    def test_movie_create(self):
        response = self.client.post(
            MOVIE_URL,
            {
                "title": "Title",
                "description": "Description",
                "duration": 90,
                "genres": [self.genre.pk],
                "actors": [self.actor.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        movie_id = response.json()["id"]
        movie = Movie.objects.get(pk=movie_id)
        movie_genres = set(movie.genres.values_list("pk", flat=True))
        movie_actors = set(movie.actors.values_list("pk", flat=True))

        self.assertEqual(Movie.objects.count(), 2)
        self.assertEqual(movie_actors, {self.actor.pk})
        self.assertEqual(movie_genres, {self.genre.pk})

    def test_movie_update_not_allowed(self):
        response = self.client.put(
            detail_url(self.movie.pk),
            {
                "id": 1,
                "title": "Title",
                "description": "Description",
                "duration": 90,
                "genres": [self.genre.pk],
                "actors": [self.actor.pk],
            },
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_movie_partial_update_not_allowed(self):
        response = self.client.patch(
            detail_url(self.movie.pk),
            {
                "id": 1,
                "genres": [self.genre.pk],
            },
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_movie_delete_not_allowed(self):
        response = self.client.delete(detail_url(self.movie.pk))
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )


class MovieImageUploadTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_superuser(
            email="admin@myproject.com", password="password"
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
