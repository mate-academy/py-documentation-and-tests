from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from cinema.models import Actor, Genre, Movie
from cinema.serializers import MovieDetailSerializer, MovieListSerializer

MOVIE_URL = reverse("cinema:movie-list")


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
    defaults = {
        "first_name": "George",
        "last_name": "Clooney",
    }
    defaults.update(params)

    return Actor.objects.create(**defaults)


def detail_url(movie_id):
    return reverse("cinema:movie-detail", args=[movie_id])


class UnauthenticatedMovieApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required_for_create_movie(self):
        payload = {
            "title": "Movie",
            "description": "Description",
            "duration": 100,
        }
        res = self.client.post(MOVIE_URL, payload)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_auth_required_for_update_and_delete_movie(self):
        movie = sample_movie()
        url = detail_url(movie.id)

        put_res = self.client.put(
            url,
            {
                "title": "Updated",
                "description": "Updated",
                "duration": 110,
            },
        )
        patch_res = self.client.patch(url, {"title": "Patched"})
        delete_res = self.client.delete(url)

        self.assertEqual(
            put_res.status_code, status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(
            patch_res.status_code, status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(
            delete_res.status_code, status.HTTP_401_UNAUTHORIZED
        )


class AuthenticatedMovieApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            "user@cinema.com", "testpassword123"
        )
        self.admin = get_user_model().objects.create_superuser(
            "admin.user@cinema.com", "1qazcde3"
        )
        self.client.force_authenticate(self.user)

    def test_list_movies(self):
        sample_movie(title="Inception")
        sample_movie(title="Tenet")

        res = self.client.get(MOVIE_URL)
        movies = Movie.objects.order_by("id")
        serializer = MovieListSerializer(movies, many=True)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_filter_movies_by_title(self):
        movie1 = sample_movie(title="The Matrix")
        movie2 = sample_movie(title="The Matrix Reloaded")
        movie3 = sample_movie(title="Interstellar")

        res = self.client.get(MOVIE_URL, {"title": "matrix"})

        serializer1 = MovieListSerializer(movie1)
        serializer2 = MovieListSerializer(movie2)
        serializer3 = MovieListSerializer(movie3)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(serializer1.data, res.data)
        self.assertIn(serializer2.data, res.data)
        self.assertNotIn(serializer3.data, res.data)

    def test_filter_movies_by_genres(self):
        genre1 = sample_genre(name="Sci-Fi")
        genre2 = sample_genre(name="Comedy")

        movie1 = sample_movie(title="Dune")
        movie2 = sample_movie(title="Superbad")
        movie3 = sample_movie(title="No genre")

        movie1.genres.add(genre1)
        movie2.genres.add(genre2)

        res = self.client.get(
            MOVIE_URL, {"genres": f"{genre1.id},{genre2.id}"}
        )

        serializer1 = MovieListSerializer(movie1)
        serializer2 = MovieListSerializer(movie2)
        serializer3 = MovieListSerializer(movie3)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(serializer1.data, res.data)
        self.assertIn(serializer2.data, res.data)
        self.assertNotIn(serializer3.data, res.data)

    def test_filter_movies_by_actors(self):
        actor1 = sample_actor(first_name="Keanu", last_name="Reeves")
        actor2 = sample_actor(first_name="Brad", last_name="Pitt")

        movie1 = sample_movie(title="John Wick")
        movie2 = sample_movie(title="Fight Club")
        movie3 = sample_movie(title="Other Movie")

        movie1.actors.add(actor1)
        movie2.actors.add(actor2)

        res = self.client.get(MOVIE_URL, {"actors": f"{actor1.id}"})

        serializer1 = MovieListSerializer(movie1)
        serializer2 = MovieListSerializer(movie2)
        serializer3 = MovieListSerializer(movie3)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(serializer1.data, res.data)
        self.assertNotIn(serializer2.data, res.data)
        self.assertNotIn(serializer3.data, res.data)

    def test_retrieve_movie_detail(self):
        movie = sample_movie()
        movie.genres.add(sample_genre())
        movie.actors.add(sample_actor())

        url = detail_url(movie.id)
        res = self.client.get(url)

        serializer = MovieDetailSerializer(movie)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_create_movie_forbidden_for_regular_user(self):
        payload = {
            "title": "Avatar",
            "description": "Pandora",
            "duration": 162,
        }
        res = self.client.post(MOVIE_URL, payload)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_movie_by_admin(self):
        self.client.force_authenticate(self.admin)
        genre = sample_genre(name="Action")
        actor = sample_actor(first_name="Tom", last_name="Cruise")

        payload = {
            "title": "Top Gun",
            "description": "Fighter pilots",
            "duration": 110,
            "genres": [genre.id],
            "actors": [actor.id],
        }
        res = self.client.post(MOVIE_URL, payload)
        movie = Movie.objects.get(id=res.data["id"])

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(movie.title, payload["title"])
        self.assertIn(genre, movie.genres.all())
        self.assertIn(actor, movie.actors.all())

    def test_put_movie_forbidden_for_regular_user(self):
        movie = sample_movie(title="Old Title")
        url = detail_url(movie.id)
        payload = {
            "title": "New Title",
            "description": "Updated description",
            "duration": 120,
        }
        res = self.client.put(url, payload)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_patch_movie_forbidden_for_regular_user(self):
        movie = sample_movie(title="Old Title")
        url = detail_url(movie.id)
        res = self.client.patch(url, {"title": "Patched Title"})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_movie_forbidden_for_regular_user(self):
        movie = sample_movie()
        url = detail_url(movie.id)
        res = self.client.delete(url)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_put_movie_by_admin(self):
        self.client.force_authenticate(self.admin)
        genre = sample_genre(name="Sci-Fi")
        actor = sample_actor(first_name="Keanu", last_name="Reeves")
        movie = sample_movie(
            title="Initial Title",
            description="Initial description",
            duration=100,
        )
        url = detail_url(movie.id)
        payload = {
            "title": "Replaced Title",
            "description": "Replaced description",
            "duration": 130,
            "genres": [genre.id],
            "actors": [actor.id],
        }

        res = self.client.put(url, payload)
        movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(movie.title, "Replaced Title")
        self.assertEqual(movie.description, "Replaced description")
        self.assertEqual(movie.duration, 130)
        self.assertIn(genre, movie.genres.all())
        self.assertIn(actor, movie.actors.all())

    def test_patch_movie_by_admin(self):
        self.client.force_authenticate(self.admin)
        movie = sample_movie(title="Initial Title", duration=100)
        url = detail_url(movie.id)

        res = self.client.patch(url, {"title": "Patched Title"})
        movie.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(movie.title, "Patched Title")
        self.assertEqual(movie.duration, 100)

    def test_delete_movie_by_admin(self):
        self.client.force_authenticate(self.admin)
        movie = sample_movie()
        url = detail_url(movie.id)

        res = self.client.delete(url)

        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Movie.objects.filter(id=movie.id).exists())
