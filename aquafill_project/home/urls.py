from django.urls import path
from . import views

app_name = 'home'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('report/', views.report_station_view, name='report'),
    path('refill/<int:station_id>/', views.refill_station_action, name='refill'),

    # SQL JOIN implementation – reports with related station & reporter data
    path('join/reports/', views.join_reports_view, name='join_reports'),

    # SQL SUBQUERY implementation – stations that have at least one report
    path('subquery/stations/', views.subquery_stations_view, name='subquery_stations'),
]
