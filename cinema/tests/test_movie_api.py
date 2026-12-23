import io
import tempfile
import os
import shutil

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from rest_framework.test import APIClient
from rest_framework import status

from cinema.models import Movie, MovieSession, CinemaHall, Genre, Actor
from cinema.serializers import MovieDetailSerializer, MovieListSerializer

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


TEMP_MEDIA_ROOT = tempfile.mkdtemp()


def make_image_file() -> SimpleUploadedFile:
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, format="JPEG")
    return SimpleUploadedFile(
        "poster.jpg", buffer.getvalue(), content_type="image/jpeg"
    )


class ClearThrottleMixin:
    def clear_throttle_history(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)


class UnauthenticatedMovieApiTests(ClearThrottleMixin, TestCase):
    def setUp(self) -> None:
        self.clear_throttle_history()
        self.client = APIClient()
        self.movie = sample_movie()

    def test_auth_required(self) -> None:
        requests = {
            "list": self.client.get(MOVIE_URL),
            "retrieve": self.client.get(detail_url(self.movie.id)),
            "create": self.client.post(MOVIE_URL, {}),
            "upload": self.client.post(image_upload_url(self.movie.id), {}),
        }
        for name, response in requests.items():
            with self.subTest(name):
                self.assertEqual(
                    response.status_code, status.HTTP_401_UNAUTHORIZED
                )


class AuthenticatedMovieApiTests(ClearThrottleMixin, TestCase):
    def setUp(self) -> None:
        self.clear_throttle_history()
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            "user@cinema.com", "secret1"
        )
        self.client.force_authenticate(self.user)

        self.drama = sample_genre(name="Drama")
        self.comedy = sample_genre(name="Comedy")
        self.clooney = sample_actor(first_name="George", last_name="Clooney")
        self.pitt = sample_actor(first_name="Brad", last_name="Pitt")

        self.ocean = sample_movie(title="Ocean's Eleven")
        self.ocean.genres.add(self.drama, self.comedy)
        self.ocean.actors.add(self.clooney, self.pitt)
        self.fight_club = sample_movie(title="Fight Club")
        self.fight_club.genres.add(self.drama)
        self.fight_club.actors.add(self.pitt)
        self.no_relations = sample_movie(title="Silent Film")

    def assert_titles(self, url: str, titles: list[str]) -> None:
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [movie["title"] for movie in response.data], titles
        )

    def test_list_movies(self) -> None:
        response = self.client.get(MOVIE_URL)

        movies = Movie.objects.order_by("title")
        serializer = MovieListSerializer(movies, many=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, serializer.data)

    def test_list_shows_names_of_genres_and_actors(self) -> None:
        response = self.client.get(MOVIE_URL, {"title": "ocean"})

        movie = response.data[0]
        self.assertEqual(sorted(movie["genres"]), ["Comedy", "Drama"])
        self.assertEqual(
            sorted(movie["actors"]), ["Brad Pitt", "George Clooney"]
        )

    def test_filter_by_title_ignores_letter_case(self) -> None:
        self.assert_titles(f"{MOVIE_URL}?title=CLUB", ["Fight Club"])
        self.assert_titles(f"{MOVIE_URL}?title=xyz", [])

    def test_filter_by_genres(self) -> None:
        self.assert_titles(
            f"{MOVIE_URL}?genres={self.comedy.id}", ["Ocean's Eleven"]
        )
        self.assert_titles(
            f"{MOVIE_URL}?genres={self.drama.id},{self.comedy.id}",
            ["Fight Club", "Ocean's Eleven"],
        )

    def test_filter_by_actors(self) -> None:
        self.assert_titles(
            f"{MOVIE_URL}?actors={self.clooney.id}", ["Ocean's Eleven"]
        )
        self.assert_titles(
            f"{MOVIE_URL}?actors={self.clooney.id},{self.pitt.id}",
            ["Fight Club", "Ocean's Eleven"],
        )

    def test_filters_can_be_combined(self) -> None:
        self.assert_titles(
            f"{MOVIE_URL}?title=club&genres={self.drama.id}"
            f"&actors={self.pitt.id}",
            ["Fight Club"],
        )
        self.assert_titles(
            f"{MOVIE_URL}?title=club&actors={self.clooney.id}", []
        )

    def test_retrieve_movie_detail(self) -> None:
        response = self.client.get(detail_url(self.ocean.id))

        serializer = MovieDetailSerializer(self.ocean)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, serializer.data)
        self.assertEqual(
            sorted(actor["full_name"] for actor in response.data["actors"]),
            ["Brad Pitt", "George Clooney"],
        )

    def test_retrieve_missing_movie(self) -> None:
        response = self.client.get(detail_url(999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_regular_user_cannot_create_or_upload(self) -> None:
        created = self.client.post(
            MOVIE_URL,
            {"title": "New", "description": "Text", "duration": 90},
        )
        uploaded = self.client.post(
            image_upload_url(self.ocean.id),
            {"image": make_image_file()},
            format="multipart",
        )

        self.assertEqual(created.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(uploaded.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Movie.objects.filter(title="New").exists())

    def test_list_uses_constant_number_of_queries(self) -> None:
        for number in range(5):
            movie = sample_movie(title=f"Movie {number}")
            movie.genres.add(self.drama)
            movie.actors.add(self.pitt)

        with self.assertNumQueries(3):
            self.client.get(MOVIE_URL)


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class AdminMovieApiTests(ClearThrottleMixin, TestCase):
    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self) -> None:
        self.clear_throttle_history()
        self.client = APIClient()
        self.admin = get_user_model().objects.create_superuser(
            "admin@cinema.com", "secret1"
        )
        self.client.force_authenticate(self.admin)
        self.genre = sample_genre()
        self.actor = sample_actor()
        self.movie = sample_movie(title="Up in the Air")

    def test_create_movie(self) -> None:
        payload = {
            "title": "Gravity",
            "description": "Space",
            "duration": 91,
            "genres": [self.genre.id],
            "actors": [self.actor.id],
        }

        response = self.client.post(MOVIE_URL, payload)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(id=response.data["id"])
        for field in ("title", "description", "duration"):
            self.assertEqual(getattr(movie, field), payload[field])
        self.assertEqual(list(movie.genres.all()), [self.genre])
        self.assertEqual(list(movie.actors.all()), [self.actor])

    def test_create_movie_with_wrong_data(self) -> None:
        payloads = (
            {"description": "No title", "duration": 90},
            {"title": "Bad", "description": "Text", "duration": "long"},
            {
                "title": "Bad",
                "description": "Text",
                "duration": 90,
                "genres": [999],
            },
        )
        for payload in payloads:
            with self.subTest(payload):
                response = self.client.post(MOVIE_URL, payload)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
        self.assertEqual(Movie.objects.count(), 1)

    def test_update_and_delete_are_not_allowed(self) -> None:
        url = detail_url(self.movie.id)
        responses = {
            "put": self.client.put(url, {"title": "New"}),
            "patch": self.client.patch(url, {"title": "New"}),
            "delete": self.client.delete(url),
        }
        for name, response in responses.items():
            with self.subTest(name):
                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.title, "Up in the Air")

    def test_upload_image_file_name(self) -> None:
        response = self.client.post(
            image_upload_url(self.movie.id),
            {"image": make_image_file()},
            format="multipart",
        )

        self.movie.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertRegex(
            self.movie.image.name,
            r"^uploads/movies/up-in-the-air-[0-9a-f-]{36}\.jpg$",
        )
        self.assertTrue(os.path.exists(self.movie.image.path))


class JwtAndThrottlingTests(ClearThrottleMixin, TestCase):
    def setUp(self) -> None:
        self.clear_throttle_history()
        self.client = APIClient()
        get_user_model().objects.create_user("jwt@cinema.com", "secret1")

    def get_tokens(self) -> dict:
        return self.client.post(
            "/api/user/token/",
            {"email": "jwt@cinema.com", "password": "secret1"},
        ).data

    def test_jwt_access_token_gives_access(self) -> None:
        tokens = self.get_tokens()

        access = tokens["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        movies = self.client.get(MOVIE_URL)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer wrong")
        wrong = self.client.get(MOVIE_URL)

        self.assertEqual(movies.status_code, status.HTTP_200_OK)
        self.assertEqual(wrong.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_and_verify_tokens(self) -> None:
        tokens = self.get_tokens()

        refreshed = self.client.post(
            "/api/user/token/refresh/", {"refresh": tokens["refresh"]}
        )
        verified = self.client.post(
            "/api/user/token/verify/", {"token": refreshed.data["access"]}
        )

        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.status_code, status.HTTP_200_OK)

    def test_anonymous_user_is_limited_to_10_requests(self) -> None:
        codes = [
            self.client.post("/api/user/token/", {}).status_code
            for _ in range(11)
        ]

        self.assertEqual(codes[:10], [status.HTTP_400_BAD_REQUEST] * 10)
        self.assertEqual(codes[10], status.HTTP_429_TOO_MANY_REQUESTS)

    def test_logged_in_user_is_limited_to_30_requests(self) -> None:
        user = get_user_model().objects.get(email="jwt@cinema.com")
        self.client.force_authenticate(user)

        codes = [self.client.get(MOVIE_URL).status_code for _ in range(31)]

        self.assertEqual(codes[:30], [status.HTTP_200_OK] * 30)
        self.assertEqual(codes[30], status.HTTP_429_TOO_MANY_REQUESTS)


class DocumentationTests(ClearThrottleMixin, TestCase):
    def setUp(self) -> None:
        self.clear_throttle_history()
        self.client = APIClient()

    def test_query_params_are_documented(self) -> None:
        response = self.client.get("/api/schema/", {"format": "json"})
        paths = response.json()["paths"]
        expected = {
            "/api/cinema/movies/": {"title", "genres", "actors"},
            "/api/cinema/movie_sessions/": {"date", "movie"},
        }

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for path, names in expected.items():
            parameters = {
                parameter["name"]: parameter.get("description")
                for parameter in paths[path]["get"]["parameters"]
            }
            for name in names:
                with self.subTest(path=path, parameter=name):
                    self.assertTrue(parameters.get(name))

    def test_swagger_and_redoc_pages_open(self) -> None:
        for url in ("/api/doc/swagger/", "/api/doc/redoc/"):
            with self.subTest(url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
