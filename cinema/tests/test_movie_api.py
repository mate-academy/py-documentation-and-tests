import os
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from cinema.models import Actor, CinemaHall, Genre, Movie, MovieSession
from cinema.serializers import MovieDetailSerializer, MovieListSerializer

MOVIE_URL = reverse("cinema:movie-list")
MOVIE_SESSION_URL = reverse("cinema:moviesession-list")


def sample_movie(**params) -> Movie:
    defaults = {
        "title": "Sample movie",
        "description": "Sample description",
        "duration": 90,
    }
    defaults.update(params)
    return Movie.objects.create(**defaults)


def sample_genre(**params) -> Genre:
    defaults = {"name": "Drama"}
    defaults.update(params)
    return Genre.objects.create(**defaults)


def sample_actor(**params) -> Actor:
    defaults = {"first_name": "George", "last_name": "Clooney"}
    defaults.update(params)
    return Actor.objects.create(**defaults)


def sample_movie_session(**params) -> MovieSession:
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


def image_upload_url(movie_id: int) -> str:
    return reverse("cinema:movie-upload-image", args=[movie_id])


def detail_url(movie_id: int) -> str:
    return reverse("cinema:movie-detail", args=[movie_id])


class UnauthenticatedMovieApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(MOVIE_URL)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedMovieApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            "user@test.com", "testpass123"
        )
        self.client.force_authenticate(self.user)

    def test_list_movies(self):
        sample_movie()
        movie_with_relations = sample_movie(title="Another movie")
        movie_with_relations.genres.add(sample_genre())
        movie_with_relations.actors.add(sample_actor())

        res = self.client.get(MOVIE_URL)

        movies = Movie.objects.all()
        serializer = MovieListSerializer(movies, many=True)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_filter_movies_by_title(self):
        movie_matching = sample_movie(title="Titanic")
        movie_other = sample_movie(title="Avatar")

        res = self.client.get(MOVIE_URL, {"title": "tita"})

        self.assertIn(MovieListSerializer(movie_matching).data, res.data)
        self.assertNotIn(MovieListSerializer(movie_other).data, res.data)

    def test_filter_movies_by_genres(self):
        genre_drama = sample_genre(name="Drama")
        genre_comedy = sample_genre(name="Comedy")
        movie_drama = sample_movie(title="Drama movie")
        movie_comedy = sample_movie(title="Comedy movie")
        movie_without_genre = sample_movie(title="No genre movie")
        movie_drama.genres.add(genre_drama)
        movie_comedy.genres.add(genre_comedy)

        res = self.client.get(
            MOVIE_URL, {"genres": f"{genre_drama.id},{genre_comedy.id}"}
        )

        self.assertIn(MovieListSerializer(movie_drama).data, res.data)
        self.assertIn(MovieListSerializer(movie_comedy).data, res.data)
        self.assertNotIn(
            MovieListSerializer(movie_without_genre).data, res.data
        )

    def test_filter_movies_by_actors(self):
        actor_first = sample_actor(first_name="Brad", last_name="Pitt")
        actor_second = sample_actor(first_name="Tom", last_name="Hanks")
        movie_first = sample_movie(title="First movie")
        movie_second = sample_movie(title="Second movie")
        movie_without_actor = sample_movie(title="No actor movie")
        movie_first.actors.add(actor_first)
        movie_second.actors.add(actor_second)

        res = self.client.get(
            MOVIE_URL, {"actors": f"{actor_first.id},{actor_second.id}"}
        )

        self.assertIn(MovieListSerializer(movie_first).data, res.data)
        self.assertIn(MovieListSerializer(movie_second).data, res.data)
        self.assertNotIn(
            MovieListSerializer(movie_without_actor).data, res.data
        )

    def test_retrieve_movie_detail(self):
        movie = sample_movie()
        movie.genres.add(sample_genre())
        movie.actors.add(sample_actor())

        res = self.client.get(detail_url(movie.id))

        serializer = MovieDetailSerializer(movie)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_retrieve_movie_not_found(self):
        res = self.client.get(detail_url(999))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_movie_forbidden(self):
        payload = {
            "title": "Movie",
            "description": "Description",
            "duration": 90,
        }

        res = self.client.post(MOVIE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_upload_image_forbidden(self):
        movie = sample_movie()

        res = self.client.post(image_upload_url(movie.id), {})

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminMovieApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            "admin@test.com", "testpass123", is_staff=True
        )
        self.client.force_authenticate(self.user)

    def test_create_movie(self):
        genre = sample_genre()
        actor = sample_actor()
        payload = {
            "title": "Movie",
            "description": "Description",
            "duration": 90,
            "genres": [genre.id],
            "actors": [actor.id],
        }

        res = self.client.post(MOVIE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(id=res.data["id"])
        self.assertEqual(movie.title, payload["title"])
        self.assertEqual(movie.description, payload["description"])
        self.assertEqual(movie.duration, payload["duration"])

    def test_create_movie_with_genres_and_actors(self):
        genre = sample_genre()
        actor = sample_actor()
        payload = {
            "title": "Movie",
            "description": "Description",
            "duration": 90,
            "genres": [genre.id],
            "actors": [actor.id],
        }

        res = self.client.post(MOVIE_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(id=res.data["id"])
        self.assertIn(genre, movie.genres.all())
        self.assertIn(actor, movie.actors.all())

    def test_create_movie_invalid_payload(self):
        res = self.client.post(MOVIE_URL, {"title": ""})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_put_movie_not_allowed(self):
        movie = sample_movie()
        payload = {
            "title": "New title",
            "description": "New description",
            "duration": 100,
        }

        res = self.client.put(detail_url(movie.id), payload)

        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_delete_movie_not_allowed(self):
        movie = sample_movie()

        res = self.client.delete(detail_url(movie.id))

        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class MovieImageUploadTests(TestCase):
    def setUp(self):
        cache.clear()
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

    def _upload_image(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            return self.client.post(
                image_upload_url(self.movie.id),
                {"image": ntf},
                format="multipart",
            )

    def test_upload_image_to_movie(self):
        res = self._upload_image()
        self.movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("image", res.data)
        self.assertTrue(os.path.exists(self.movie.image.path))

    def test_upload_image_bad_request(self):
        res = self.client.post(
            image_upload_url(self.movie.id),
            {"image": "not image"},
            format="multipart",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_image_to_movie_list(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            res = self.client.post(
                MOVIE_URL,
                {
                    "title": "Title",
                    "description": "Description",
                    "duration": 90,
                    "genres": [self.genre.id],
                    "actors": [self.actor.id],
                    "image": ntf,
                },
                format="multipart",
            )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(title="Title")
        self.assertFalse(movie.image)

    def test_image_url_is_shown_on_movie_detail(self):
        self._upload_image()
        res = self.client.get(detail_url(self.movie.id))

        self.assertIn("image", res.data)

    def test_image_url_is_shown_on_movie_list(self):
        self._upload_image()
        res = self.client.get(MOVIE_URL)

        self.assertIn("image", res.data[0].keys())

    def test_image_url_is_shown_on_movie_session_list(self):
        self._upload_image()
        res = self.client.get(MOVIE_SESSION_URL)

        self.assertIn("movie_image", res.data[0].keys())
