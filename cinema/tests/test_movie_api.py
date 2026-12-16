import os
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from cinema.models import Actor, CinemaHall, Genre, Movie, MovieSession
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
    """Return URL for movie image upload"""
    return reverse("cinema:movie-upload-image", args=[movie_id])


def detail_url(movie_id):
    return reverse("cinema:movie-detail", args=[movie_id])


class UnauthenticatedMovieApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(MOVIE_URL)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedMovieApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test@cinema.com",
            password="testpassword123",
        )
        self.client.force_authenticate(self.user)

    def test_list_movies(self):
        genre = sample_genre(name="Sci-Fi")
        actor = sample_actor(first_name="Cillian", last_name="Murphy")
        movie = sample_movie(title="Inception")
        movie.genres.add(genre)
        movie.actors.add(actor)

        res = self.client.get(MOVIE_URL)
        movies = Movie.objects.prefetch_related("genres", "actors")
        serializer = MovieListSerializer(movies, many=True)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_filter_movies_by_title(self):
        movie_one = sample_movie(title="The Matrix")
        movie_two = sample_movie(title="Matrix Reloaded")
        movie_three = sample_movie(title="Interstellar")

        res = self.client.get(MOVIE_URL, {"title": "matrix"})
        serializer = MovieListSerializer(
            [movie_two, movie_one], many=True
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)
        self.assertNotIn(movie_three.title, str(res.data))

    def test_filter_movies_by_genres(self):
        genre_action = sample_genre(name="Action")
        genre_drama = sample_genre(name="Drama")
        genre_comedy = sample_genre(name="Comedy")

        movie_one = sample_movie(title="Movie One")
        movie_two = sample_movie(title="Movie Two")
        movie_three = sample_movie(title="Movie Three")

        movie_one.genres.add(genre_action)
        movie_two.genres.add(genre_drama)
        movie_three.genres.add(genre_comedy)

        res = self.client.get(
            MOVIE_URL,
            {"genres": f"{genre_action.id},{genre_drama.id}"},
        )

        serializer_one = MovieListSerializer(movie_one)
        serializer_two = MovieListSerializer(movie_two)
        serializer_three = MovieListSerializer(movie_three)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(serializer_one.data, res.data)
        self.assertIn(serializer_two.data, res.data)
        self.assertNotIn(serializer_three.data, res.data)

    def test_filter_movies_by_actors(self):
        actor_one = sample_actor(first_name="Tom", last_name="Hardy")
        actor_two = sample_actor(first_name="Florence", last_name="Pugh")
        actor_three = sample_actor(first_name="Ryan", last_name="Gosling")

        movie_one = sample_movie(title="Dunkirk")
        movie_two = sample_movie(title="Oppenheimer")
        movie_three = sample_movie(title="Blade Runner")

        movie_one.actors.add(actor_one)
        movie_two.actors.add(actor_two)
        movie_three.actors.add(actor_three)

        res = self.client.get(
            MOVIE_URL,
            {"actors": f"{actor_one.id},{actor_two.id}"},
        )

        serializer_one = MovieListSerializer(movie_one)
        serializer_two = MovieListSerializer(movie_two)
        serializer_three = MovieListSerializer(movie_three)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(serializer_one.data, res.data)
        self.assertIn(serializer_two.data, res.data)
        self.assertNotIn(serializer_three.data, res.data)

    def test_retrieve_movie_detail(self):
        genre = sample_genre(name="Thriller")
        actor = sample_actor(first_name="Jake", last_name="Gyllenhaal")
        movie = sample_movie(title="Prisoners")
        movie.genres.add(genre)
        movie.actors.add(actor)

        url = detail_url(movie.id)
        res = self.client.get(url)
        serializer = MovieDetailSerializer(movie)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_create_movie_forbidden_for_regular_user(self):
        payload = {
            "title": "Forbidden Movie",
            "description": "Should not be created",
            "duration": 95,
        }
        res = self.client.post(MOVIE_URL, payload)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_movie_forbidden_for_regular_user(self):
        movie = sample_movie()
        url = detail_url(movie.id)
        payload = {
            "title": "Updated Title",
            "description": "Updated description",
            "duration": 110,
        }
        res = self.client.put(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_partial_update_movie_forbidden_for_regular_user(self):
        movie = sample_movie()
        url = detail_url(movie.id)
        payload = {"title": "Patched Title"}
        res = self.client.patch(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_movie_forbidden_for_regular_user(self):
        movie = sample_movie()
        url = detail_url(movie.id)
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminMovieApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = get_user_model().objects.create_user(
            email="admin@cinema.com",
            password="adminpassword123",
            is_staff=True,
        )
        self.client.force_authenticate(self.admin)

    def test_create_movie_with_genres_and_actors(self):
        genre_one = sample_genre(name="Adventure")
        genre_two = sample_genre(name="Fantasy")
        actor_one = sample_actor(first_name="Ian", last_name="McKellen")

        payload = {
            "title": "The Fellowship of the Ring",
            "description": "Journey to Mount Doom",
            "duration": 178,
            "genres": [genre_one.id, genre_two.id],
            "actors": [actor_one.id],
        }
        res = self.client.post(MOVIE_URL, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        movie = Movie.objects.get(id=res.data["id"])
        self.assertEqual(movie.title, payload["title"])
        self.assertEqual(movie.description, payload["description"])
        self.assertEqual(movie.duration, payload["duration"])
        self.assertEqual(list(movie.genres.all()), [genre_one, genre_two])
        self.assertEqual(list(movie.actors.all()), [actor_one])

    def test_create_movie_invalid_data(self):
        payload = {
            "title": "",
            "description": "Missing title",
            "duration": "not-an-integer",
        }
        res = self.client.post(MOVIE_URL, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_movie(self):
        genre = sample_genre(name="Sci-Fi")
        actor = sample_actor(first_name="Keanu", last_name="Reeves")
        movie = sample_movie(title="Old Title")
        url = detail_url(movie.id)
        payload = {
            "title": "New Title",
            "description": "New description",
            "duration": 135,
            "genres": [genre.id],
            "actors": [actor.id],
        }
        res = self.client.put(url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        movie.refresh_from_db()
        self.assertEqual(movie.title, payload["title"])
        self.assertEqual(movie.description, payload["description"])
        self.assertEqual(movie.duration, payload["duration"])
        self.assertEqual(list(movie.genres.all()), [genre])
        self.assertEqual(list(movie.actors.all()), [actor])

    def test_partial_update_movie(self):
        genre = sample_genre(name="Drama")
        movie = sample_movie(title="Initial Title", duration=100)
        movie.genres.add(genre)
        url = detail_url(movie.id)
        payload = {"title": "Partially Updated Title"}

        res = self.client.patch(url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        movie.refresh_from_db()
        self.assertEqual(movie.title, "Partially Updated Title")
        self.assertEqual(movie.duration, 100)
        self.assertEqual(list(movie.genres.all()), [genre])

    def test_delete_movie(self):
        movie = sample_movie()
        url = detail_url(movie.id)

        res = self.client.delete(url)

        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Movie.objects.filter(id=movie.id).exists())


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
