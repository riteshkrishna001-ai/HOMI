from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from homi import views as homi_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('homi.urls')),
]

if settings.DEBUG:
    urlpatterns += [
        path('400/', homi_views.error_400, name='preview_400'),
        path('403/', homi_views.error_403, name='preview_403'),
        path('403-csrf/', homi_views.error_403_csrf, name='preview_403_csrf'),
        path('404/', homi_views.error_404, name='preview_404'),
        path('500/', homi_views.error_500, name='preview_500'),
    ]

handler400 = 'homi.views.error_400'
handler403 = 'homi.views.error_403'
handler404 = 'homi.views.error_404'
handler500 = 'homi.views.error_500'
