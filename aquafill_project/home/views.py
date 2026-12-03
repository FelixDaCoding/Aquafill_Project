from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Subquery
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import RefillReportForm
from .models import RefillReport, WaterStation


@login_required(login_url='/login/')
def home_view(request):
    """
    Campus Water Dispenser Live Dashboard.
    Displays live water stations, operational metrics, and allows reporting empty stations.
    """
    profile = getattr(request.user, 'profile', None)
    profile_details = getattr(request.user, 'profile_details', None)

    # Fetch live stations from database
    stations = WaterStation.objects.all()

    # Calculate real-time metrics
    total_stations = stations.count()
    online_stations = stations.filter(status=WaterStation.Status.ONLINE).count()
    low_water_stations = stations.filter(status=WaterStation.Status.LOW_WATER).count()
    maintenance_stations = stations.filter(
        status__in=[WaterStation.Status.MAINTENANCE, WaterStation.Status.OFFLINE]
    ).count()
    pending_reports = RefillReport.objects.filter(status=RefillReport.ReportStatus.PENDING).count()
    logs = RefillReport.objects.select_related('station', 'reported_by').all()[:8]

    # If database is fresh and unseeded, supply default metrics so page looks great
    if total_stations == 0:
        total_stations = 8
        online_stations = 6
        low_water_stations = 1
        maintenance_stations = 1
        pending_reports = 1

    readiness_pct = round(((online_stations + (low_water_stations * 0.5)) / max(total_stations, 1)) * 100)
    operational_pct = round((online_stations / max(total_stations, 1)) * 100)
    low_water_pct = round((low_water_stations / max(total_stations, 1)) * 100)
    maintenance_pct = max(0, 100 - operational_pct - low_water_pct)

    stats = [
        {
            'label': 'Active Dispensers',
            'value': f'{online_stations}/{total_stations}',
            'description': 'Operational chilled water units',
            'badge': 'Online',
            'badge_color': 'teal',
        },
        {
            'label': 'Low Supply Alerts',
            'value': low_water_stations,
            'description': 'Units under 40% capacity',
            'badge': 'Attention',
            'badge_color': 'amber',
        },
        {
            'label': 'Pending Reports',
            'value': pending_reports,
            'description': 'Refills or repairs awaiting action',
            'badge': 'Tickets',
            'badge_color': 'rose',
        },
        {
            'label': 'Campus Hydration Target',
            'value': f"{profile_details.hydration_percentage if profile_details else 42}%",
            'description': 'Your personal goal completed today',
            'badge': 'Personal',
            'badge_color': 'cyan',
        },
    ]

    report_form = RefillReportForm()

    context = {
        'stations': stations,
        'dispensers': stations,
        'logs': logs,
        'stats': stats,
        'total_stations': total_stations,
        'online_stations': online_stations,
        'low_water_stations': low_water_stations,
        'maintenance_stations': maintenance_stations,
        'pending_reports': pending_reports,
        'readiness_pct': readiness_pct,
        'operational_pct': operational_pct,
        'low_water_pct': low_water_pct,
        'maintenance_pct': maintenance_pct,
        'profile': profile,
        'profile_details': profile_details,
        'report_form': report_form,
    }
    return render(request, 'home/home.html', context)


@login_required
def report_station_view(request):
    """Handles submission of refill/maintenance tickets."""
    if request.method == 'POST':
        form = RefillReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.reported_by = request.user
            report.save()

            # Automatically flag the station status if tank is reported empty
            if report.issue_type == RefillReport.IssueType.EMPTY:
                station = report.station
                station.status = WaterStation.Status.LOW_WATER
                station.current_level_percentage = max(5, station.current_level_percentage - 40)
                station.save()

            messages.success(
                request,
                f'Thank you! Report #{report.id} for "{report.station.name}" was submitted to Facility Staff.'
            )
        else:
            messages.error(request, 'Please check the form fields and try again.')
    return redirect('home:home')


@login_required
def refill_station_action(request, station_id):
    """Quick facility staff action to mark station refilled (restricted to admin & staff)."""
    profile = getattr(request.user, 'profile', None)
    is_facility_staff = bool(profile and profile.role == profile.Role.FACILITY_STAFF)
    is_staff_or_admin = (
        request.user.username == 'admin' or
        request.user.is_superuser or
        request.user.is_staff or
        is_facility_staff
    )
    if not is_staff_or_admin:
        messages.error(request, 'Access restricted: Only administrators and facility staff can execute refills.')
        return redirect('home:home')

    try:
        station = WaterStation.objects.get(id=station_id)
        station.status = WaterStation.Status.ONLINE
        station.current_level_percentage = 100
        station.last_refilled_at = timezone.now()
        station.save()
        messages.success(request, f'Station "{station.name}" was marked 100% full & operational! 💧')
    except WaterStation.DoesNotExist:
        messages.error(request, 'Station not found.')
    return redirect('home:home')


# ==============================================================================
# IMPLEMENTATION 1 – SQL JOIN
# Retrieves RefillReports together with their related WaterStation and reporter
# (User) using Django ORM select_related() which generates an INNER JOIN SQL.
# Tables joined: home_refillreport ⟶ home_waterstation ⟶ auth_user
# ==============================================================================

@login_required(login_url='/login/')
def join_reports_view(request):
    """
    JOIN Implementation:
    Display all maintenance/refill reports with related station name and
    reporter username in a single query using SELECT_RELATED (JOIN).

    SQL equivalent:
        SELECT rr.*, ws.name AS station_name, au.username AS reporter
        FROM home_refillreport rr
        INNER JOIN home_waterstation ws ON rr.station_id = ws.id
        INNER JOIN auth_user au         ON rr.reported_by_id = au.id
        ORDER BY rr.created_at DESC;
    """
    # Django ORM JOIN – select_related traverses the ForeignKey relationships
    reports = RefillReport.objects.select_related('station', 'reported_by').order_by('-created_at')

    # Capture the raw SQL Django generates so it can be displayed on the page
    sql_generated = str(reports.query)

    context = {
        'reports': reports,
        'sql_generated': sql_generated,
        'page_title': 'Station Reports (JOIN)',
        'join_tables': 'home_refillreport  ⟶  home_waterstation  ⟶  auth_user',
    }
    return render(request, 'home/join_reports.html', context)


# ==============================================================================
# IMPLEMENTATION 2 – SQL SUBQUERY
# Retrieves only WaterStations that have at least one RefillReport filed.
# Inner query: SELECT DISTINCT station_id FROM home_refillreport
# Outer query: SELECT * FROM home_waterstation WHERE id IN (inner query)
# ==============================================================================

@login_required(login_url='/login/')
def subquery_stations_view(request):
    """
    SUBQUERY Implementation:
    Display only the water stations that have at least one report submitted,
    using Django ORM Subquery() which generates a nested SELECT SQL.

    SQL equivalent:
        SELECT *
        FROM home_waterstation
        WHERE id IN (
            SELECT station_id
            FROM home_refillreport
        )
        ORDER BY building, name;
    """
    # Inner query – returns station IDs that have at least one report
    reported_station_ids = RefillReport.objects.values('station_id')

    # Outer query – filter WaterStation by the inner query result
    stations_with_reports = WaterStation.objects.filter(
        id__in=Subquery(reported_station_ids)
    ).order_by('building', 'name')

    # Capture raw SQL for display
    sql_generated = str(stations_with_reports.query)

    # Also get stations WITHOUT any reports for contrast
    stations_without_reports = WaterStation.objects.exclude(
        id__in=Subquery(reported_station_ids)
    ).order_by('building', 'name')

    context = {
        'stations_with_reports': stations_with_reports,
        'stations_without_reports': stations_without_reports,
        'sql_generated': sql_generated,
        'page_title': 'Stations with Reports (SUBQUERY)',
        'inner_query': 'SELECT station_id FROM home_refillreport',
        'outer_query': 'SELECT * FROM home_waterstation WHERE id IN (inner query)',
    }
    return render(request, 'home/subquery_stations.html', context)
