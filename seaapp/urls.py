from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from search import views as search_views

from .views import AdminLogoutView

urlpatterns = [
    path("django-admin/", admin.site.urls),
    # Must come before the Wagtail admin URLs so that it replaces their logout.
    path("admin/logout/", AdminLogoutView.as_view(), name="wagtailadmin_logout"),
    # Everyone logs in on the one login page, admins included.
    path(
        "admin/login/",
        RedirectView.as_view(pattern_name="membership:login", query_string=True),
        name="wagtailadmin_login",
    ),
    path("admin/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("search/", search_views.search, name="search"),
    path("account/", include("accounts.urls")),
    # Sign in with Google (django-allauth). Its own login page is replaced by
    # the site's single login.
    path(
        "auth/login/",
        RedirectView.as_view(pattern_name="membership:login", query_string=True),
    ),
    path("auth/", include("allauth.urls")),
    path("", include("membership.urls")),
]


if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    # Serve static and media files from development server
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns = urlpatterns + [
    # For anything not caught by a more specific rule above, hand over to
    # Wagtail's page serving mechanism. This should be the last pattern in
    # the list:
    path("", include(wagtail_urls)),
    # Alternatively, if you want Wagtail pages to be served from a subpath
    # of your site, rather than the site root:
    #    path("pages/", include(wagtail_urls)),
]
