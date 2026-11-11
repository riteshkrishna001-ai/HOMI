from django.urls import path, re_path

from . import views

urlpatterns = [
    path('', views.landing, name='landing'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('explore/', views.explore, name='explore'),
    path('places/', views.places_view, name='places'),
    path('community/', views.community, name='community'),
    path('community/ask/', views.ask_question, name='ask_question'),
    path('community/<int:question_id>/answer/', views.post_answer, name='post_answer'),
    path('community/answers/<int:answer_id>/helpful/', views.toggle_helpful, name='toggle_helpful'),
    path('friends/', views.friends, name='friends'),
    path('study/', views.study, name='study'),
    path('study/create/', views.create_study_group, name='create_study_group'),
    path('study/<int:group_id>/toggle/', views.toggle_study_group, name='toggle_study_group'),
    path('events/', views.events, name='events'),
    path('events/<int:event_id>/rsvp/', views.toggle_event_rsvp, name='toggle_event_rsvp'),
    path('messages/', views.messages_view, name='messages'),
    path('emergency/', views.emergency, name='emergency'),
    path('offline-emergency/', views.offline_emergency, name='offline_emergency'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/clear/', views.clear_activity, name='clear_activity'),
    # JSON APIs
    path('api/places/<int:place_id>/save/', views.toggle_save_place, name='api_save_place'),
    path('api/messages/', views.api_messages, name='api_messages'),
    path('api/messages/send/', views.send_message, name='api_send_message'),
    path('api/emergency/', views.api_emergency, name='api_emergency'),
    # Service worker at root scope
    path('sw.js', views.service_worker, name='service_worker'),
    # Legacy .html compatibility redirects
    re_path(r'^(?P<page>[a-z]+\.html)$', views.legacy_html_redirect),
]
