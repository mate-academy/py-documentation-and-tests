from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from cinema.models import Actor, Genre, Movie

User = get_user_model()


class MovieViewSetTests(APITestCase):
    """Tests for MovieViewSet.

    Adjust model fields, serializer payloads and URL names to match your project.
    This example assumes:
      - User has email and password fields;
      - Genre has a name field;
      - Actor has first_name and last_name fields;
      - Movie has title, description, duration, genres, actors and image fields;
      - the router namespace is "cinema".
    """

    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@test.com",
            password="admin12345",
        )
        self.user = User.objects.create_user(
            email="user@test.com",
            password="user12345",
        )
        self.client.force_authenticate(user=self.user)

        self.genre = Genre.objects.create(name="Action")
        self.actor = Actor.objects.create(
            first_name="Tom",
            last_name="Cruise",
        )

        self.movie = Movie.objects.create(
            title="Mission Impossible",
            description="Action movie",
            duration=120,
        )
        self.movie.genres.add(self.genre)
        self.movie.actors.add(self.actor)

        self.list_url = reverse("cinema:movie-list")
        self.detail_url = reverse(
            "cinema:movie-detail",
            args=[self.movie.pk],
        )

    # LIST / RETRIEVE

    def test_get_movies_list(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_get_movie_detail(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.movie.title)

    def test_retrieve_nonexistent_movie(self):
        url = reverse("cinema:movie-detail", args=[99999])

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # FILTERS

    def test_filter_movies_by_title(self):
        response = self.client.get(self.list_url, {"title": "mission"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_title_no_results(self):
        response = self.client.get(self.list_url, {"title": "nonexistent"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_filter_movies_by_genres(self):
        response = self.client.get(
            self.list_url,
            {"genres": str(self.genre.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_genres_no_results(self):
        response = self.client.get(self.list_url, {"genres": "99999"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_filter_movies_by_actors(self):
        response = self.client.get(
            self.list_url,
            {"actors": str(self.actor.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_movies_by_actors_no_results(self):
        response = self.client.get(self.list_url, {"actors": "99999"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_filter_movies_by_multiple_genres(self):
        second_genre = Genre.objects.create(name="Comedy")
        second_movie = Movie.objects.create(
            title="Comedy movie",
            description="Funny movie",
            duration=90,
        )
        second_movie.genres.add(second_genre)

        response = self.client.get(
            self.list_url,
            {"genres": f"{self.genre.pk},{second_genre.pk}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_movies_by_title_and_genres(self):
        response = self.client.get(
            self.list_url,
            {
                "title": "mission",
                "genres": str(self.genre.pk),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_filter_returns_movie_only_once(self):
        # A movie matching more than one selected genre should not be duplicated.
        second_genre = Genre.objects.create(name="Adventure")
        self.movie.genres.add(second_genre)

        response = self.client.get(
            self.list_url,
            {"genres": f"{self.genre.pk},{second_genre.pk}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    # CREATE / PERMISSIONS

    def test_create_movie_as_admin(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            "title": "New Movie",
            "description": "New description",
            "duration": 100,
            "genres": [self.genre.pk],
            "actors": [self.actor.pk],
        }
        response = self.client.post(
            self.list_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertTrue(Movie.objects.filter(title="New Movie").exists())

    def test_create_movie_as_user_forbidden(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            self.list_url,
            {
                "title": "New Movie",
                "description": "Description",
                "duration": 100,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_create_movie_unauthorized(self):
        response = self.client.post(self.list_url, {}, format="json")

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # IMAGE UPLOAD

    @staticmethod
    def create_test_image():
        image = Image.new("RGB", (100, 100))
        image_io = BytesIO()
        image.save(image_io, format="JPEG")

        return SimpleUploadedFile(
            "test.jpg",
            image_io.getvalue(),
            content_type="image/jpeg",
        )

    def test_upload_image_as_admin(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse(
            "cinema:movie-upload-image",
            args=[self.movie.pk],
        )

        response = self.client.post(
            url,
            {"image": self.create_test_image()},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.movie.refresh_from_db()
        self.assertTrue(self.movie.image)

    def test_upload_image_as_user_forbidden(self):
        self.client.force_authenticate(user=self.user)
        url = reverse(
            "cinema:movie-upload-image",
            args=[self.movie.pk],
        )

        response = self.client.post(
            url,
            {"image": self.create_test_image()},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_upload_image_unauthorized(self):
        url = reverse(
            "cinema:movie-upload-image",
            args=[self.movie.pk],
        )

        response = self.client.post(
            url,
            {"image": self.create_test_image()},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_update_movie_as_admin(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            "title": "Updated Movie",
            "description": "Updated description",
            "duration": 150,
            "genres": [self.genre.id],
            "actors": [self.actor.id],
        }

        response = self.client.put(
            self.detail_url,
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.movie.refresh_from_db()
        self.assertEqual(self.movie.title, "Updated Movie")

    def test_partial_update_movie_as_admin(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            self.detail_url,
            {"title": "New Title"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.movie.refresh_from_db()
        self.assertEqual(self.movie.title, "New Title")

    def test_update_movie_as_user_forbidden(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.patch(
            self.detail_url,
            {"title": "New Title"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_put_movie_as_user_forbidden(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.put(
            self.detail_url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_delete_movie_as_admin(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Movie.objects.filter(id=self.movie.id).exists()
        )

    def test_delete_movie_as_user_forbidden(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.delete(self.detail_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertTrue(
            Movie.objects.filter(id=self.movie.id).exists()
        )
