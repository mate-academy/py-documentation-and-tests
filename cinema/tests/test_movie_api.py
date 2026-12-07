import tempfile
import os

from PIL import Image
from django.core.cache import cache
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


class MovieApiTests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)

        media_settings = self.settings(MEDIA_ROOT=self.temp_media.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

        cache.clear()
        self.addCleanup(cache.clear)

        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="user@example.com",
            password="testpass123",
        )
        self.admin = get_user_model().objects.create_superuser(
            email="admin@example.com",
            password="testpass123",
        )
        self.client.force_authenticate(self.user)

        self.drama = sample_genre(name="Drama")
        self.comedy = sample_genre(name="Comedy")
        self.actor = sample_actor()
        self.other_actor = sample_actor(
            first_name="Emma",
            last_name="Watson",
        )

        self.movie = sample_movie(title="Batman")
        self.movie.genres.add(self.drama, self.comedy)
        self.movie.actors.add(self.actor, self.other_actor)

        self.other_movie = sample_movie(title="Titanic")
        self.other_movie.genres.add(self.drama)
        self.other_movie.actors.add(self.other_actor)

        self.third_movie = sample_movie(title="Superman")
        self.third_movie.genres.add(self.comedy)
        self.third_movie.actors.add(self.actor)

        self.payload = {
            "title": "New movie",
            "description": "Movie description",
            "duration": 120,
            "genres": [self.drama.id],
            "actors": [self.actor.id],
        }

    def test_authentication_required(self):
        self.client.force_authenticate(user=None)

        responses = [
            self.client.get(MOVIE_URL),
            self.client.get(detail_url(self.movie.id)),
            self.client.post(
                MOVIE_URL,
                self.payload,
                format="json",
            ),
        ]

        for response in responses:
            with self.subTest(status=response.status_code):
                self.assertEqual(
                    response.status_code,
                    status.HTTP_401_UNAUTHORIZED,
                )

        self.assertEqual(Movie.objects.count(), 3)

    def test_list_movies(self):
        response = self.client.get(MOVIE_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)

        movie = next(
            item for item in response.data if item["id"] == self.movie.id
        )

        self.assertEqual(
            set(movie),
            {
                "id",
                "title",
                "description",
                "duration",
                "genres",
                "actors",
                "image",
            },
        )
        self.assertEqual(movie["title"], "Batman")
        self.assertEqual(movie["description"], self.movie.description)
        self.assertEqual(movie["duration"], self.movie.duration)
        self.assertCountEqual(movie["genres"], ["Drama", "Comedy"])
        self.assertCountEqual(
            movie["actors"],
            ["George Clooney", "Emma Watson"],
        )
        self.assertIsNone(movie["image"])

    def test_movie_filters(self):
        cases = [
            ({"title": "BAT"}, [self.movie.id]),
            ({"title": "Missing"}, []),
            (
                {"genres": str(self.drama.id)},
                [self.movie.id, self.other_movie.id],
            ),
            (
                {"actors": str(self.actor.id)},
                [self.movie.id, self.third_movie.id],
            ),
            (
                {"genres": f"{self.drama.id},{self.comedy.id}"},
                [
                    self.movie.id,
                    self.other_movie.id,
                    self.third_movie.id,
                ],
            ),
            (
                {"actors": f"{self.actor.id},{self.other_actor.id}"},
                [
                    self.movie.id,
                    self.other_movie.id,
                    self.third_movie.id,
                ],
            ),
            (
                {
                    "title": "bat",
                    "genres": str(self.drama.id),
                    "actors": str(self.actor.id),
                },
                [self.movie.id],
            ),
            (
                {
                    "genres": str(self.drama.id),
                    "actors": str(self.actor.id),
                },
                [self.movie.id],
            ),
        ]

        for params, expected_ids in cases:
            with self.subTest(params=params):
                response = self.client.get(MOVIE_URL, params)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_200_OK,
                )
                self.assertCountEqual(
                    [item["id"] for item in response.data],
                    expected_ids,
                )

    def test_regular_user_cannot_create_movie(self):
        response = self.client.post(
            MOVIE_URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Movie.objects.count(), 3)

    def test_admin_can_create_movie(self):
        self.client.force_authenticate(self.admin)

        response = self.client.post(
            MOVIE_URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Movie.objects.count(), 4)

        movie = Movie.objects.get(pk=response.data["id"])
        self.assertEqual(movie.title, self.payload["title"])
        self.assertEqual(movie.description, self.payload["description"])
        self.assertEqual(movie.duration, self.payload["duration"])
        self.assertCountEqual(movie.genres.all(), [self.drama])
        self.assertCountEqual(movie.actors.all(), [self.actor])

    def test_retrieve_movie_details(self):
        self.client.force_authenticate(self.user)
        url = detail_url(self.movie.pk)

        res = self.client.get(url)

        self.assertEqual(res.status_code, 200)
        self.assertCountEqual(
            [
                {"id": self.drama.id, "name": self.drama.name},
                {"id": self.comedy.id, "name": self.comedy.name},
            ],
            res.data["genres"],
        )
        self.assertCountEqual(
            [
                {
                    "id": self.actor.id,
                    "first_name": self.actor.first_name,
                    "last_name": self.actor.last_name,
                    "full_name": self.actor.full_name,
                },
                {
                    "id": self.other_actor.id,
                    "first_name": self.other_actor.first_name,
                    "last_name": self.other_actor.last_name,
                    "full_name": self.other_actor.full_name,
                },
            ],
            res.data["actors"],
        )
        self.assertIsNone(res.data["image"])

    def test_retrieve_missing_movie(self):
        url = detail_url(100)
        res = self.client.get(url)
        self.assertEqual(res.status_code, 404)

    def test_admin_cannot_create_invalid_movie(self):
        self.client.force_authenticate(self.admin)

        for changes in [
            {"title": ""},
            {"duration": "invalid"},
            {"genres": [999999]},
            {"actors": [999999]},
        ]:
            with self.subTest(changes=changes):
                response = self.client.post(
                    MOVIE_URL,
                    {**self.payload, **changes},
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )
                self.assertEqual(Movie.objects.count(), 3)

    def test_movie_update_and_delete_not_allowed(self):
        self.client.force_authenticate(self.admin)
        url = detail_url(self.movie.id)

        for method in ("put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    url,
                    {"title": "Changed"},
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

        self.movie.refresh_from_db()
        self.assertEqual(self.movie.title, "Batman")
        self.assertEqual(Movie.objects.count(), 3)

    def test_regular_user_cannot_upload_image(self):
        user = get_user_model().objects.create_user(
            email="regular@example.com",
            password="testpass123",
        )
        self.client.force_authenticate(user=user)

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            Image.new("RGB", (10, 10)).save(image, format="JPEG")
            image.seek(0)
            response = self.client.post(
                image_upload_url(self.movie.id),
                {"image": image},
                format="multipart",
            )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.image)

    def test_unauthenticated_user_cannot_upload_image(self):
        self.client.force_authenticate(user=None)

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            Image.new("RGB", (10, 10)).save(image, format="JPEG")
            image.seek(0)
            response = self.client.post(
                image_upload_url(self.movie.id),
                {"image": image},
                format="multipart",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.image)
