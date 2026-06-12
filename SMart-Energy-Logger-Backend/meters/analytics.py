"""
Analytics and Data Export Views
Provides aggregated data for charts and export endpoints
"""

from rest_framework import generics, status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.shortcuts import get_object_or_404
from django.db.models import Sum, Avg, Count, Q, Max
from django.utils import timezone
from django.http import HttpResponse
from datetime import timedelta, datetime
import json
import csv
from decimal import Decimal

from .models import Meter, LoadSwitchAuditLog
from telemetry.models import TelemetryData
from tokens.models import EnergyToken
from payments.models import Payment
from users.permissions import IsOwnerOrAdmin, IsAdmin


class MeterAnalyticsView(APIView):
    """Get analytics data for a meter (power consumption, costs, etc.)"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get time period from query params
        period = request.query_params.get('period', 'monthly')  # daily, weekly, monthly, yearly
        days = self._get_days_for_period(period)
        start_date = timezone.now() - timedelta(days=days)
        
        # Get telemetry data
        telemetry = TelemetryData.objects.filter(
            meter=meter,
            server_timestamp__gte=start_date
        )
        
        # Get token data
        tokens = EnergyToken.objects.filter(
            meter=meter,
            generated_at__gte=start_date
        )
        
        # Get payment data
        payments = Payment.objects.filter(
            user=meter.user,
            created_at__gte=start_date
        )
        
        # Aggregate data
        analytics = {
            'meter_id': str(meter.id),
            'serial_number': meter.serial_number,
            'period': period,
            'start_date': start_date.isoformat(),
            'end_date': timezone.now().isoformat(),
            
            # Power consumption
            'total_energy_consumed_kwh': float(telemetry.aggregate(Sum('energy'))['energy__sum'] or 0),
            'avg_daily_consumption': self._calculate_avg_daily(telemetry, 'energy', days),
            'peak_power_kw': float(telemetry.aggregate(Max('power'))['power__max'] or 0),
            
            # Token data
            'total_tokens_generated': tokens.count(),
            'total_token_value': float(tokens.aggregate(Sum('value'))['value__sum'] or 0),
            'applied_tokens': tokens.filter(status='APPLIED').count(),
            
            # Payment data
            'total_payments': float(payments.aggregate(Sum('amount'))['amount__sum'] or 0),
            'payment_count': payments.count(),
            
            # Credit balance
            'current_balance': float(meter.credit_balance),
            'load_connected': meter.load_connected,
        }
        
        return Response(analytics)
    
    @staticmethod
    def _get_days_for_period(period):
        """Get number of days for period"""
        periods = {
            'daily': 1,
            'weekly': 7,
            'monthly': 30,
            'yearly': 365,
        }
        return periods.get(period, 30)
    
    @staticmethod
    def _calculate_avg_daily(queryset, field, days):
        """Calculate average per day"""
        total = float(queryset.aggregate(Sum(field))[f'{field}__sum'] or 0)
        if days <= 0:
            return 0
        return total / days


class MeterChartDataView(APIView):
    """Get data for charts - returns time-series data"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        chart_type = request.query_params.get('type', 'power_consumption')  # power_consumption, cost, tokens, status
        period = request.query_params.get('period', 'monthly')
        
        if chart_type == 'power_consumption':
            data = self._get_power_chart_data(meter, period)
        elif chart_type == 'cost':
            data = self._get_cost_chart_data(meter, period)
        elif chart_type == 'tokens':
            data = self._get_token_chart_data(meter, period)
        elif chart_type == 'status':
            data = self._get_status_chart_data(meter, period)
        else:
            return Response(
                {'error': 'Invalid chart type'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return Response(data)
    
    def _get_power_chart_data(self, meter, period):
        """Get power consumption chart data"""
        days = {'daily': 1, 'weekly': 7, 'monthly': 30, 'yearly': 365}.get(period, 30)
        start_date = timezone.now() - timedelta(days=days)
        
        telemetry = TelemetryData.objects.filter(
            meter=meter,
            server_timestamp__gte=start_date
        ).order_by('server_timestamp').values('server_timestamp', 'energy', 'power')
        
        return {
            'type': 'power_consumption',
            'period': period,
            'labels': [t['server_timestamp'].isoformat() for t in telemetry],
            'datasets': [
                {
                    'label': 'Power (W)',
                    'data': [float(t['power'] or 0) for t in telemetry],
                    'borderColor': '#FF6384',
                    'fill': False,
                },
                {
                    'label': 'Cumulative Energy (kWh)',
                    'data': [float(t['energy'] or 0) for t in telemetry],
                    'borderColor': '#36A2EB',
                    'fill': False,
                }
            ]
        }
    
    def _get_cost_chart_data(self, meter, period):
        """Get cost/payment chart data"""
        days = {'daily': 1, 'weekly': 7, 'monthly': 30, 'yearly': 365}.get(period, 30)
        start_date = timezone.now() - timedelta(days=days)
        
        payments = Payment.objects.filter(
            user=meter.user,
            created_at__gte=start_date
        ).order_by('created_at').values('created_at', 'amount')
        
        return {
            'type': 'cost',
            'period': period,
            'labels': [p['created_at'].isoformat() for p in payments],
            'datasets': [
                {
                    'label': 'Payment Amount (KES)',
                    'data': [float(p['amount']) for p in payments],
                    'borderColor': '#4BC0C0',
                    'backgroundColor': 'rgba(76, 192, 192, 0.1)',
                }
            ]
        }
    
    def _get_token_chart_data(self, meter, period):
        """Get token usage chart data"""
        days = {'daily': 1, 'weekly': 7, 'monthly': 30, 'yearly': 365}.get(period, 30)
        start_date = timezone.now() - timedelta(days=days)
        
        tokens = EnergyToken.objects.filter(
            meter=meter,
            generated_at__gte=start_date
        ).order_by('generated_at').values('generated_at', 'value', 'token_type')
        
        return {
            'type': 'tokens',
            'period': period,
            'labels': [t['generated_at'].isoformat() for t in tokens],
            'datasets': [
                {
                    'label': 'Token Value (KES)',
                    'data': [float(t['value']) for t in tokens],
                    'borderColor': '#FF9F40',
                    'backgroundColor': 'rgba(255, 159, 64, 0.1)',
                }
            ]
        }
    
    def _get_status_chart_data(self, meter, period):
        """Get device/load status timeline"""
        days = {'daily': 1, 'weekly': 7, 'monthly': 30, 'yearly': 365}.get(period, 30)
        start_date = timezone.now() - timedelta(days=days)
        
        events = LoadSwitchAuditLog.objects.filter(
            meter=meter,
            initiated_at__gte=start_date
        ).order_by('initiated_at').values('initiated_at', 'action', 'status')
        
        return {
            'type': 'status',
            'period': period,
            'labels': [e['initiated_at'].isoformat() for e in events],
            'datasets': [
                {
                    'label': 'Load Status (1=ON, 0=OFF)',
                    'data': [1 if e['action'] == 'ON' else 0 for e in events],
                    'borderColor': '#C9CBCF',
                    'backgroundColor': 'rgba(201, 203, 207, 0.1)',
                }
            ]
        }


class DataExportView(APIView):
    """Export meter data in various formats"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request, meter_id):
        meter = get_object_or_404(Meter, pk=meter_id)
        
        # Check permissions
        if request.user.role not in ['ADMIN', 'TECHNICIAN'] and meter.user != request.user:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        export_format = request.query_params.get('format', 'csv')  # csv, xlsx, pdf, json
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Parse dates
        if start_date:
            start_date = datetime.fromisoformat(start_date)
        else:
            start_date = timezone.now() - timedelta(days=90)
        
        if end_date:
            end_date = datetime.fromisoformat(end_date)
        else:
            end_date = timezone.now()
        
        # Gather all data
        data = self._gather_export_data(meter, start_date, end_date)
        
        # Format and return
        if export_format == 'json':
            return self._export_json(data, meter)
        elif export_format == 'csv':
            return self._export_csv(data, meter)
        elif export_format == 'xlsx':
            return self._export_xlsx(data, meter)
        elif export_format == 'pdf':
            return self._export_pdf(data, meter)
        else:
            return Response(
                {'error': 'Unsupported format'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @staticmethod
    def _gather_export_data(meter, start_date, end_date):
        """Gather all relevant data for export"""
        return {
            'meter': {
                'serial_number': meter.serial_number,
                'user': meter.user.get_full_name(),
                'billing_mode': meter.billing_mode,
                'export_date': timezone.now().isoformat(),
                'period': f"{start_date.isoformat()} to {end_date.isoformat()}",
            },
            'telemetry': list(
                TelemetryData.objects.filter(
                    meter=meter,
                    timestamp__range=[start_date, end_date]
                ).values('timestamp', 'energy_kwh', 'power_kw', 'temperature', 'humidity')
            ),
            'tokens': list(
                EnergyToken.objects.filter(
                    meter=meter,
                    generated_at__range=[start_date, end_date]
                ).values('token_code', 'value', 'token_type', 'status', 'generated_at', 'applied_at')
            ),
            'payments': list(
                Payment.objects.filter(
                    user=meter.user,
                    created_at__range=[start_date, end_date]
                ).values('phone_number', 'amount', 'status', 'created_at')
            ),
            'load_switches': list(
                LoadSwitchAuditLog.objects.filter(
                    meter=meter,
                    initiated_at__range=[start_date, end_date]
                ).values('action', 'status', 'reason', 'initiated_at', 'completed_at')
            ),
        }
    
    @staticmethod
    def _export_json(data, meter):
        """Export as JSON"""
        # Convert Decimal and datetime objects
        def default_handler(obj):
            if isinstance(obj, Decimal):
                return float(obj)
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
        
        response = HttpResponse(
            json.dumps(data, default=default_handler, indent=2),
            content_type='application/json'
        )
        response['Content-Disposition'] = f'attachment; filename="meter_{meter.serial_number}_export.json"'
        return response
    
    @staticmethod
    def _export_csv(data, meter):
        """Export as CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="meter_{meter.serial_number}_export.csv"'
        
        writer = csv.writer(response)
        
        # Write header
        writer.writerow(['Smart Energy Logger - Data Export'])
        writer.writerow([f"Meter: {data['meter']['serial_number']}"])
        writer.writerow([f"User: {data['meter']['user']}"])
        writer.writerow([f"Period: {data['meter']['period']}"])
        writer.writerow([])
        
        # Telemetry section
        if data['telemetry']:
            writer.writerow(['TELEMETRY DATA'])
            writer.writerow(['Timestamp', 'Energy (kWh)', 'Power (kW)', 'Temperature (°C)', 'Humidity (%)'])
            for row in data['telemetry']:
                writer.writerow([
                    row['timestamp'],
                    row['energy_kwh'],
                    row['power_kw'],
                    row['temperature'],
                    row['humidity'],
                ])
            writer.writerow([])
        
        # Tokens section
        if data['tokens']:
            writer.writerow(['TOKEN DATA'])
            writer.writerow(['Token Code', 'Value (KES)', 'Type', 'Status', 'Generated', 'Applied'])
            for row in data['tokens']:
                writer.writerow([
                    row['token_code'],
                    row['value'],
                    row['token_type'],
                    row['status'],
                    row['generated_at'],
                    row['applied_at'],
                ])
            writer.writerow([])
        
        # Payments section
        if data['payments']:
            writer.writerow(['PAYMENT DATA'])
            writer.writerow(['Phone', 'Amount (KES)', 'Status', 'Date'])
            for row in data['payments']:
                writer.writerow([
                    row['phone_number'],
                    row['amount'],
                    row['status'],
                    row['created_at'],
                ])
            writer.writerow([])
        
        # Load switches section
        if data['load_switches']:
            writer.writerow(['LOAD SWITCH LOG'])
            writer.writerow(['Action', 'Status', 'Reason', 'Initiated', 'Completed'])
            for row in data['load_switches']:
                writer.writerow([
                    row['action'],
                    row['status'],
                    row['reason'],
                    row['initiated_at'],
                    row['completed_at'],
                ])
        
        return response
    
    @staticmethod
    def _export_xlsx(data, meter):
        """Export as Excel (.xlsx)"""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
            
            wb = Workbook()
            ws = wb.active
            ws.title = 'Meter Data'
            
            # Header section
            ws['A1'] = 'Smart Energy Logger - Data Export'
            ws['A1'].font = Font(bold=True, size=14)
            ws['A2'] = f"Meter: {data['meter']['serial_number']}"
            ws['A3'] = f"User: {data['meter']['user']}"
            ws['A4'] = f"Period: {data['meter']['period']}"
            
            current_row = 6
            
            # Telemetry data
            if data['telemetry']:
                ws[f'A{current_row}'] = 'TELEMETRY DATA'
                ws[f'A{current_row}'].font = Font(bold=True)
                current_row += 1
                
                headers = ['Timestamp', 'Energy (kWh)', 'Power (kW)', 'Temperature (°C)', 'Humidity (%)']
                for col, header in enumerate(headers, 1):
                    ws.cell(row=current_row, column=col, value=header)
                    ws.cell(row=current_row, column=col).font = Font(bold=True)
                
                current_row += 1
                for row in data['telemetry']:
                    ws.cell(row=current_row, column=1, value=row['timestamp'])
                    ws.cell(row=current_row, column=2, value=row['energy_kwh'])
                    ws.cell(row=current_row, column=3, value=row['power_kw'])
                    ws.cell(row=current_row, column=4, value=row['temperature'])
                    ws.cell(row=current_row, column=5, value=row['humidity'])
                    current_row += 1
                
                current_row += 1
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = get_column_letter(column[0].column)
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                ws.column_dimensions[column_letter].width = adjusted_width
            
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="meter_{meter.serial_number}_export.xlsx"'
            wb.save(response)
            return response
        
        except ImportError:
            return HttpResponse(
                json.dumps({'error': 'openpyxl not installed'}),
                content_type='application/json',
                status=500
            )
    
    @staticmethod
    def _export_pdf(data, meter):
        """Export as PDF"""
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib import colors
            
            buffer = HttpResponse(content_type='application/pdf')
            buffer['Content-Disposition'] = f'attachment; filename="meter_{meter.serial_number}_export.pdf"'
            
            doc = SimpleDocTemplate(buffer, pagesize=A4)
            elements = []
            styles = getSampleStyleSheet()
            
            # Title
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=16,
                textColor=colors.HexColor('#1f77b4'),
                spaceAfter=12,
            )
            elements.append(Paragraph('Smart Energy Logger - Data Export', title_style))
            elements.append(Spacer(1, 0.3*inch))
            
            # Meter info
            info_data = [
                ['Meter Serial:', data['meter']['serial_number']],
                ['User:', data['meter']['user']],
                ['Period:', data['meter']['period']],
            ]
            
            info_table = Table(info_data, colWidths=[2*inch, 4*inch])
            info_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ]))
            elements.append(info_table)
            elements.append(Spacer(1, 0.3*inch))
            
            # Telemetry table
            if data['telemetry']:
                elements.append(Paragraph('Telemetry Data', styles['Heading2']))
                telemetry_data = [['Timestamp', 'Energy (kWh)', 'Power (kW)', 'Temp (°C)', 'Humidity (%)']]
                telemetry_data.extend([
                    [
                        str(row['timestamp'])[:19],
                        f"{row['energy_kwh']:.3f}" if row['energy_kwh'] else '-',
                        f"{row['power_kw']:.2f}" if row['power_kw'] else '-',
                        f"{row['temperature']:.1f}" if row['temperature'] else '-',
                        f"{row['humidity']:.1f}" if row['humidity'] else '-',
                    ]
                    for row in data['telemetry'][:20]  # Limit to 20 rows for PDF readability
                ])
                
                telemetry_table = Table(telemetry_data, colWidths=[1.8*inch, 1.2*inch, 1.2*inch, 1.2*inch, 1.2*inch])
                telemetry_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                ]))
                elements.append(telemetry_table)
                elements.append(Spacer(1, 0.2*inch))
            
            doc.build(elements)
            return buffer
        
        except ImportError:
            return HttpResponse(
                json.dumps({'error': 'reportlab not installed'}),
                content_type='application/json',
                status=500
            )
