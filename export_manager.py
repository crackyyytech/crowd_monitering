import csv
from datetime import datetime
import os
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import io

class ExportManager:
    def __init__(self, database):
        self.db = database
        self.export_dir = 'exports'
        self.ensure_directory()
    
    def ensure_directory(self):
        if not os.path.exists(self.export_dir):
            os.makedirs(self.export_dir)
    
    def export_to_csv(self, limit=1000):
        records = self.db.get_recent_records(limit)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'crowd_data_{timestamp}.csv'
        filepath = os.path.join(self.export_dir, filename)
        
        with open(filepath, 'w', newline='') as csvfile:
            fieldnames = ['timestamp', 'count', 'density']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for record in records:
                writer.writerow(record)
        
        return filepath
    
    def get_statistics(self, limit=1000):
        # Delegate to database for consistent stats
        stats = self.db.get_statistics(limit)
        if stats:
            return stats
        # Fallback: compute from recent records
        records = self.db.get_recent_records(limit)
        if not records:
            return None
        counts    = [r['count'] for r in records]
        densities = [r['density'] for r in records]
        d = {'Low': 0, 'Medium': 0, 'High': 0, 'Danger': 0}
        for dn in densities:
            d[dn] = d.get(dn, 0) + 1
        return {
            'total_records':        len(records),
            'average_count':        round(sum(counts) / len(counts), 1),
            'max_count':            max(counts),
            'min_count':            min(counts),
            'density_distribution': d,
            'first_record':         records[0]['timestamp'],
            'last_record':          records[-1]['timestamp'],
        }
    
    def generate_report_html(self, stats):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'report_{timestamp}.html'
        filepath = os.path.join(self.export_dir, filename)
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Crowd Monitoring Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #1e3c72; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                th {{ background-color: #1e3c72; color: white; }}
                .stat-box {{ background: #f0f0f0; padding: 15px; margin: 10px 0; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <h1>Crowd Monitoring System - Analytics Report</h1>
            <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            
            <div class="stat-box">
                <h2>Summary Statistics</h2>
                <p><strong>Total Records:</strong> {stats['total_records']}</p>
                <p><strong>Average Count:</strong> {stats['average_count']:.2f} people</p>
                <p><strong>Maximum Count:</strong> {stats['max_count']} people</p>
                <p><strong>Minimum Count:</strong> {stats['min_count']} people</p>
                <p><strong>Period:</strong> {stats['first_record']} to {stats['last_record']}</p>
            </div>
            
            <h2>Density Distribution</h2>
            <table>
                <tr>
                    <th>Density Level</th>
                    <th>Count</th>
                    <th>Percentage</th>
                </tr>
                <tr>
                    <td>Low</td>
                    <td>{stats['density_distribution']['Low']}</td>
                    <td>{(stats['density_distribution']['Low']/stats['total_records']*100):.1f}%</td>
                </tr>
                <tr>
                    <td>Medium</td>
                    <td>{stats['density_distribution']['Medium']}</td>
                    <td>{(stats['density_distribution']['Medium']/stats['total_records']*100):.1f}%</td>
                </tr>
                <tr>
                    <td>High</td>
                    <td>{stats['density_distribution']['High']}</td>
                    <td>{(stats['density_distribution']['High']/stats['total_records']*100):.1f}%</td>
                </tr>
                <tr>
                    <td>Danger</td>
                    <td>{stats['density_distribution']['Danger']}</td>
                    <td>{(stats['density_distribution']['Danger']/stats['total_records']*100):.1f}%</td>
                </tr>
            </table>
        </body>
        </html>
        """
        
        with open(filepath, 'w') as f:
            f.write(html_content)
        
        return filepath

    def generate_charts_for_pdf(self, stats, records):
        """Generate chart images for PDF report"""
        chart_files = []
        
        # Create charts directory if not exists
        charts_dir = os.path.join(self.export_dir, 'charts')
        if not os.path.exists(charts_dir):
            os.makedirs(charts_dir)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 1. Density Distribution Pie Chart
        try:
            fig, ax = plt.subplots(figsize=(8, 6))
            densities = ['Low', 'Medium', 'High', 'Danger']
            counts = [
                stats['density_distribution']['Low'],
                stats['density_distribution']['Medium'],
                stats['density_distribution']['High'],
                stats['density_distribution']['Danger']
            ]
            colors_pie = ['#28a745', '#ffc107', '#ff9800', '#dc3545']
            
            ax.pie(counts, labels=densities, autopct='%1.1f%%', colors=colors_pie, startangle=90)
            ax.set_title('Crowd Density Distribution', fontsize=14, fontweight='bold')
            
            pie_chart_path = os.path.join(charts_dir, f'density_pie_{timestamp}.png')
            plt.savefig(pie_chart_path, dpi=150, bbox_inches='tight')
            plt.close()
            chart_files.append(pie_chart_path)
        except Exception as e:
            print(f"Error generating pie chart: {e}")
        
        # 2. Crowd Trend Line Chart
        try:
            if len(records) > 0:
                fig, ax = plt.subplots(figsize=(10, 5))
                
                # Get last 50 records for trend
                trend_records = records[-50:] if len(records) > 50 else records
                timestamps = [r['timestamp'].split(' ')[1] if ' ' in r['timestamp'] else r['timestamp'] for r in trend_records]
                counts_trend = [r['count'] for r in trend_records]
                
                ax.plot(counts_trend, marker='o', linewidth=2, markersize=4, color='#2a5298')
                ax.fill_between(range(len(counts_trend)), counts_trend, alpha=0.3, color='#2a5298')
                ax.set_xlabel('Time', fontsize=10)
                ax.set_ylabel('People Count', fontsize=10)
                ax.set_title('Crowd Trend Over Time', fontsize=14, fontweight='bold')
                ax.grid(True, alpha=0.3)
                
                # Show every 5th timestamp to avoid crowding
                step = max(1, len(timestamps) // 10)
                ax.set_xticks(range(0, len(timestamps), step))
                ax.set_xticklabels([timestamps[i] for i in range(0, len(timestamps), step)], rotation=45, ha='right')
                
                plt.tight_layout()
                trend_chart_path = os.path.join(charts_dir, f'trend_line_{timestamp}.png')
                plt.savefig(trend_chart_path, dpi=150, bbox_inches='tight')
                plt.close()
                chart_files.append(trend_chart_path)
        except Exception as e:
            print(f"Error generating trend chart: {e}")
        
        # 3. Hourly Distribution Bar Chart (if we have enough data)
        try:
            if len(records) > 10:
                fig, ax = plt.subplots(figsize=(10, 5))
                
                # Group by hour
                hourly_data = {}
                for record in records:
                    try:
                        hour = record['timestamp'].split(' ')[1].split(':')[0] if ' ' in record['timestamp'] else record['timestamp'].split(':')[0]
                        hourly_data[hour] = hourly_data.get(hour, []) + [record['count']]
                    except:
                        continue
                
                if hourly_data:
                    hours = sorted(hourly_data.keys())
                    avg_counts = [sum(hourly_data[h]) / len(hourly_data[h]) for h in hours]
                    
                    bars = ax.bar(hours, avg_counts, color='#2a5298', alpha=0.7)
                    ax.set_xlabel('Hour', fontsize=10)
                    ax.set_ylabel('Average People Count', fontsize=10)
                    ax.set_title('Average Crowd by Hour', fontsize=14, fontweight='bold')
                    ax.grid(True, alpha=0.3, axis='y')
                    
                    plt.tight_layout()
                    bar_chart_path = os.path.join(charts_dir, f'hourly_bar_{timestamp}.png')
                    plt.savefig(bar_chart_path, dpi=150, bbox_inches='tight')
                    plt.close()
                    chart_files.append(bar_chart_path)
        except Exception as e:
            print(f"Error generating bar chart: {e}")
        
        return chart_files
    
    def generate_report_pdf(self, stats, limit=1000):
        """Generate comprehensive PDF report with charts and statistics"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'report_{timestamp}.pdf'
        filepath = os.path.join(self.export_dir, filename)
        
        # Get records for charts
        records = self.db.get_recent_records(limit)
        
        # Generate charts
        chart_files = self.generate_charts_for_pdf(stats, records)
        
        # Create PDF
        doc = SimpleDocTemplate(filepath, pagesize=letter,
                              rightMargin=72, leftMargin=72,
                              topMargin=72, bottomMargin=18)
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1e3c72'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor('#2a5298'),
            spaceAfter=12,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        )
        
        normal_style = styles['Normal']
        
        # Title
        title = Paragraph("Crowd Monitoring System<br/>Analytics Report", title_style)
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        # Report metadata
        report_info = f"""
        <para align=center>
        <b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>
        <b>Report Period:</b> {stats['first_record']} to {stats['last_record']}<br/>
        <b>Total Records:</b> {stats['total_records']}
        </para>
        """
        elements.append(Paragraph(report_info, normal_style))
        elements.append(Spacer(1, 20))
        
        # Executive Summary
        elements.append(Paragraph("Executive Summary", heading_style))
        summary_data = [
            ['Metric', 'Value'],
            ['Total Records', str(stats['total_records'])],
            ['Average Crowd Count', f"{stats['average_count']:.2f} people"],
            ['Maximum Count', f"{stats['max_count']} people"],
            ['Minimum Count', f"{stats['min_count']} people"],
            ['Peak Density Level', self._get_peak_density(stats)],
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 3*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2a5298')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 20))
        
        # Density Distribution
        elements.append(Paragraph("Density Distribution Analysis", heading_style))
        density_data = [
            ['Density Level', 'Count', 'Percentage'],
            ['Low (Safe)', str(stats['density_distribution']['Low']), 
             f"{(stats['density_distribution']['Low']/stats['total_records']*100):.1f}%"],
            ['Medium (Moderate)', str(stats['density_distribution']['Medium']), 
             f"{(stats['density_distribution']['Medium']/stats['total_records']*100):.1f}%"],
            ['High (Crowded)', str(stats['density_distribution']['High']), 
             f"{(stats['density_distribution']['High']/stats['total_records']*100):.1f}%"],
            ['Danger (Critical)', str(stats['density_distribution']['Danger']), 
             f"{(stats['density_distribution']['Danger']/stats['total_records']*100):.1f}%"],
        ]
        
        density_table = Table(density_data, colWidths=[2*inch, 2*inch, 2*inch])
        density_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2a5298')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lightgreen, colors.lightyellow, 
                                                    colors.HexColor('#ffcc99'), colors.lightcoral]),
        ]))
        elements.append(density_table)
        elements.append(Spacer(1, 20))
        
        # Add charts
        if chart_files:
            elements.append(PageBreak())
            elements.append(Paragraph("Visual Analytics", heading_style))
            elements.append(Spacer(1, 12))
            
            for chart_file in chart_files:
                try:
                    img = Image(chart_file, width=6*inch, height=4*inch)
                    elements.append(img)
                    elements.append(Spacer(1, 20))
                except Exception as e:
                    print(f"Error adding chart to PDF: {e}")
        
        # Recommendations
        elements.append(PageBreak())
        elements.append(Paragraph("Recommendations", heading_style))
        recommendations = self._generate_recommendations(stats)
        for rec in recommendations:
            elements.append(Paragraph(f"• {rec}", normal_style))
            elements.append(Spacer(1, 6))
        
        # Footer
        elements.append(Spacer(1, 30))
        footer_text = """
        <para align=center>
        <i>This report was automatically generated by the Crowd Monitoring System.<br/>
        For more information, visit the analytics dashboard.</i>
        </para>
        """
        elements.append(Paragraph(footer_text, normal_style))
        
        # Build PDF
        doc.build(elements)
        
        # Cleanup chart files
        for chart_file in chart_files:
            try:
                if os.path.exists(chart_file):
                    os.remove(chart_file)
            except:
                pass
        
        return filepath
    
    def _get_peak_density(self, stats):
        """Get the most common density level"""
        dist = stats['density_distribution']
        max_level = max(dist, key=dist.get)
        return max_level
    
    def _generate_recommendations(self, stats):
        """Generate recommendations based on statistics"""
        recommendations = []
        
        avg_count = stats['average_count']
        danger_pct = (stats['density_distribution']['Danger'] / stats['total_records'] * 100)
        high_pct = (stats['density_distribution']['High'] / stats['total_records'] * 100)
        
        if danger_pct > 10:
            recommendations.append(
                f"<b>Critical:</b> Danger level detected in {danger_pct:.1f}% of observations. "
                "Immediate crowd control measures recommended."
            )
        
        if high_pct > 30:
            recommendations.append(
                f"<b>Warning:</b> High crowd density observed in {high_pct:.1f}% of the time. "
                "Consider implementing crowd management strategies."
            )
        
        if avg_count > 40:
            recommendations.append(
                f"<b>Capacity:</b> Average crowd count is {avg_count:.1f} people. "
                "Review capacity limits and consider additional space or time slots."
            )
        
        if stats['max_count'] > 60:
            recommendations.append(
                f"<b>Peak Management:</b> Maximum count reached {stats['max_count']} people. "
                "Implement peak hour management and queue systems."
            )
        
        if danger_pct < 1 and high_pct < 10:
            recommendations.append(
                "<b>Good Performance:</b> Crowd levels are well-managed. "
                "Continue current monitoring and management practices."
            )
        
        if not recommendations:
            recommendations.append(
                "No specific recommendations at this time. Continue monitoring crowd patterns."
            )
        
        return recommendations
