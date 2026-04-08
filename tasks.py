"""
Log Pipeline Debugger - Task Definitions
Generates raw logs, broken parsers, and ground truth for RL training
"""

import re
import json
from datetime import datetime, timedelta
import random


def get_easy_task():
    """
    Scenario: Simple Format Drift (Timestamp Format Change)
    
    The service changed its timestamp format from 'YYYY-MM-DD HH:MM:SS' 
    to 'DD/MM/YYYY HH:MM:SS' after a deployment.
    
    The broken parser only handles the old format, so newer logs fail to parse.
    """
    
    # Generate 75 realistic log entries with mixed timestamp formats
    raw_logs = """2024-03-29 10:15:23 [INFO] User 1001 logged in from 192.168.1.45
2024-03-29 10:16:01 [INFO] Database query executed successfully - duration: 234ms
29/03/2024 10:17:12 [WARNING] High memory usage detected - 87% utilized               
2024-03-29 10:18:45 [INFO] API request completed - endpoint: /api/users - status: 200
29/03/2024 10:19:33 [ERROR] Connection timeout to external service - retrying...
2024-03-29 10:20:11 [INFO] Cache invalidated for user 2034
29/03/2024 10:21:07 [INFO] Scheduled backup started
2024-03-29 10:22:54 [INFO] User 1523 updated profile settings
29/03/2024 10:23:41 [WARNING] Slow query detected - execution time: 3.2s
2024-03-29 10:24:18 [INFO] Session created for user 3421
29/03/2024 10:25:09 [ERROR] Failed to send email notification - SMTP error
2024-03-29 10:26:32 [INFO] File uploaded successfully - size: 2.3MB
29/03/2024 10:27:15 [INFO] Payment processed - transaction ID: TXN_9834
2024-03-29 10:28:03 [WARNING] Rate limit approaching - 85/100 requests
29/03/2024 10:29:44 [INFO] User 4521 logged out
2024-03-29 10:30:21 [INFO] Cron job executed - task: cleanup_old_logs
29/03/2024 10:31:08 [ERROR] Invalid authentication token received
2024-03-29 10:32:56 [INFO] Database connection pool refreshed
29/03/2024 10:33:29 [INFO] New user registration - user ID: 5643
2024-03-29 10:34:14 [WARNING] Disk space low - 15% remaining
29/03/2024 10:35:47 [INFO] API key rotated for client ABC Corp
2024-03-29 10:36:22 [INFO] Search query processed - results: 142
29/03/2024 10:37:11 [ERROR] Image processing failed - invalid format
2024-03-29 10:38:39 [INFO] Webhook delivered successfully to endpoint
29/03/2024 10:39:05 [INFO] User 6789 changed password
2024-03-29 10:40:28 [WARNING] Unusual login pattern detected for user 3344
29/03/2024 10:41:53 [INFO] Report generated - format: PDF
2024-03-29 10:42:17 [INFO] Background job queued - priority: medium
29/03/2024 10:43:34 [ERROR] Third-party API returned status 500
2024-03-29 10:44:09 [INFO] Configuration reloaded from config.yaml
29/03/2024 10:45:41 [INFO] Export completed - 5000 records exported
2024-03-29 10:46:15 [WARNING] SSL certificate expires in 30 days
29/03/2024 10:47:28 [INFO] Message published to queue - topic: user_events
2024-03-29 10:48:52 [INFO] Feature flag enabled: new_dashboard_ui
29/03/2024 10:49:06 [ERROR] Validation error - missing required field: email
2024-03-29 10:50:33 [INFO] Session expired for user 7821
29/03/2024 10:51:19 [INFO] Load balancer health check passed
2024-03-29 10:52:44 [WARNING] Deprecated API endpoint accessed - migrate to v2
29/03/2024 10:53:07 [INFO] Notification sent via push - device: iOS
2024-03-29 10:54:21 [INFO] Password reset requested for user 8934
29/03/2024 10:55:38 [ERROR] Database deadlock detected - transaction rolled back
2024-03-29 10:56:12 [INFO] Analytics event tracked - event: purchase_completed
29/03/2024 10:57:29 [INFO] Thumbnail generated for image ID: IMG_4521
2024-03-29 10:58:45 [WARNING] Concurrent modification detected - applying merge strategy
29/03/2024 10:59:03 [INFO] Subscription renewed for user 9201
2024-03-29 11:00:14 [INFO] Audit log entry created - action: admin_access
29/03/2024 11:01:37 [ERROR] Failed to acquire distributed lock - timeout
2024-03-29 11:02:22 [INFO] Invoice generated - invoice ID: INV_7743
29/03/2024 11:03:49 [INFO] User preferences synchronized across devices
2024-03-29 11:04:11 [WARNING] Memory leak suspected in module: data_processor
29/03/2024 11:05:28 [INFO] Batch processing completed - 1200 items processed
2024-03-29 11:06:53 [INFO] Access granted to resource - resource ID: RES_3321
29/03/2024 11:07:16 [ERROR] Serialization failed - unsupported data type
2024-03-29 11:08:41 [INFO] Deployment initiated - version: 2.4.1
29/03/2024 11:09:05 [INFO] Cache hit ratio: 94.2%
2024-03-29 11:10:27 [WARNING] Request queue backlog - 234 pending requests
29/03/2024 11:11:58 [INFO] OAuth token refreshed for user 1122
2024-03-29 11:12:14 [INFO] Metrics exported to monitoring system
29/03/2024 11:13:42 [ERROR] Connection refused - service unavailable
2024-03-29 11:14:09 [INFO] Tag added to resource - tag: production
29/03/2024 11:15:31 [INFO] Geolocation lookup completed - country: India
2024-03-29 11:16:47 [WARNING] Anomaly detected in traffic pattern
29/03/2024 11:17:23 [INFO] Rollback completed successfully
2024-03-29 11:18:36 [INFO] Backup verified - integrity check passed
29/03/2024 11:19:51 [ERROR] JSON parse error - malformed request body
2024-03-29 11:20:08 [INFO] Circuit breaker opened for service: payment_gateway
29/03/2024 11:21:29 [INFO] Template rendered - template: welcome_email.html
2024-03-29 11:22:42 [WARNING] Retry limit exceeded for job ID: JOB_8821
29/03/2024 11:23:15 [INFO] User 4455 added to group: premium_users
2024-03-29 11:24:38 [INFO] Archive created - size: 120MB
29/03/2024 11:25:04 [ERROR] Permission denied - insufficient privileges"""

    # The BROKEN parser - only handles old format (YYYY-MM-DD)
    def broken_parser_logic(log_line):
        """
        This parser ONLY works with the old timestamp format.
        It will fail on the new DD/MM/YYYY format.
        """
        # Regex that ONLY matches YYYY-MM-DD HH:MM:SS format
        pattern = r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \[(\w+)\] (.+)$'
        match = re.match(pattern, log_line.strip())
        
        if match:
            timestamp_str, level, message = match.groups()
            return {
                "timestamp": timestamp_str,
                "level": level,
                "message": message,
                "parsed": True
            }
        else:
            # Parser fails for new format
            return {
                "timestamp": None,
                "level": None,
                "message": log_line.strip(),
                "parsed": False,
                "error": "Failed to parse timestamp"
            }
    
    # Generate GROUND TRUTH - what all logs should look like when properly parsed

                             # If you want remove the " % " but for all the lines, you can see, set that to " percentage " as string, if u want too..

    ground_truth = [
        {"timestamp": "2024-03-29 10:15:23", "level": "INFO", "message": "User 1001 logged in from 192.168.1.45"},
        {"timestamp": "2024-03-29 10:16:01", "level": "INFO", "message": "Database query executed successfully - duration: 234ms"},
        {"timestamp": "2024-03-29 10:17:12", "level": "WARNING", "message": "High memory usage detected - 87% utilized"},
        {"timestamp": "2024-03-29 10:18:45", "level": "INFO", "message": "API request completed - endpoint: /api/users - status: 200"},
        {"timestamp": "2024-03-29 10:19:33", "level": "ERROR", "message": "Connection timeout to external service - retrying..."},
        {"timestamp": "2024-03-29 10:20:11", "level": "INFO", "message": "Cache invalidated for user 2034"},
        {"timestamp": "2024-03-29 10:21:07", "level": "INFO", "message": "Scheduled backup started"},
        {"timestamp": "2024-03-29 10:22:54", "level": "INFO", "message": "User 1523 updated profile settings"},
        {"timestamp": "2024-03-29 10:23:41", "level": "WARNING", "message": "Slow query detected - execution time: 3.2s"},
        {"timestamp": "2024-03-29 10:24:18", "level": "INFO", "message": "Session created for user 3421"},
        {"timestamp": "2024-03-29 10:25:09", "level": "ERROR", "message": "Failed to send email notification - SMTP error"},
        {"timestamp": "2024-03-29 10:26:32", "level": "INFO", "message": "File uploaded successfully - size: 2.3MB"},
        {"timestamp": "2024-03-29 10:27:15", "level": "INFO", "message": "Payment processed - transaction ID: TXN_9834"},
        {"timestamp": "2024-03-29 10:28:03", "level": "WARNING", "message": "Rate limit approaching - 85/100 requests"},
        {"timestamp": "2024-03-29 10:29:44", "level": "INFO", "message": "User 4521 logged out"},
        {"timestamp": "2024-03-29 10:30:21", "level": "INFO", "message": "Cron job executed - task: cleanup_old_logs"},
        {"timestamp": "2024-03-29 10:31:08", "level": "ERROR", "message": "Invalid authentication token received"},
        {"timestamp": "2024-03-29 10:32:56", "level": "INFO", "message": "Database connection pool refreshed"},
        {"timestamp": "2024-03-29 10:33:29", "level": "INFO", "message": "New user registration - user ID: 5643"},
        {"timestamp": "2024-03-29 10:34:14", "level": "WARNING", "message": "Disk space low - 15% remaining"},
        {"timestamp": "2024-03-29 10:35:47", "level": "INFO", "message": "API key rotated for client ABC Corp"},
        {"timestamp": "2024-03-29 10:36:22", "level": "INFO", "message": "Search query processed - results: 142"},
        {"timestamp": "2024-03-29 10:37:11", "level": "ERROR", "message": "Image processing failed - invalid format"},
        {"timestamp": "2024-03-29 10:38:39", "level": "INFO", "message": "Webhook delivered successfully to endpoint"},
        {"timestamp": "2024-03-29 10:39:05", "level": "INFO", "message": "User 6789 changed password"},
        {"timestamp": "2024-03-29 10:40:28", "level": "WARNING", "message": "Unusual login pattern detected for user 3344"},
        {"timestamp": "2024-03-29 10:41:53", "level": "INFO", "message": "Report generated - format: PDF"},
        {"timestamp": "2024-03-29 10:42:17", "level": "INFO", "message": "Background job queued - priority: medium"},
        {"timestamp": "2024-03-29 10:43:34", "level": "ERROR", "message": "Third-party API returned status 500"},
        {"timestamp": "2024-03-29 10:44:09", "level": "INFO", "message": "Configuration reloaded from config.yaml"},
        {"timestamp": "2024-03-29 10:45:41", "level": "INFO", "message": "Export completed - 5000 records exported"},
        {"timestamp": "2024-03-29 10:46:15", "level": "WARNING", "message": "SSL certificate expires in 30 days"},
        {"timestamp": "2024-03-29 10:47:28", "level": "INFO", "message": "Message published to queue - topic: user_events"},
        {"timestamp": "2024-03-29 10:48:52", "level": "INFO", "message": "Feature flag enabled: new_dashboard_ui"},
        {"timestamp": "2024-03-29 10:49:06", "level": "ERROR", "message": "Validation error - missing required field: email"},
        {"timestamp": "2024-03-29 10:50:33", "level": "INFO", "message": "Session expired for user 7821"},
        {"timestamp": "2024-03-29 10:51:19", "level": "INFO", "message": "Load balancer health check passed"},
        {"timestamp": "2024-03-29 10:52:44", "level": "WARNING", "message": "Deprecated API endpoint accessed - migrate to v2"},
        {"timestamp": "2024-03-29 10:53:07", "level": "INFO", "message": "Notification sent via push - device: iOS"},
        {"timestamp": "2024-03-29 10:54:21", "level": "INFO", "message": "Password reset requested for user 8934"},
        {"timestamp": "2024-03-29 10:55:38", "level": "ERROR", "message": "Database deadlock detected - transaction rolled back"},
        {"timestamp": "2024-03-29 10:56:12", "level": "INFO", "message": "Analytics event tracked - event: purchase_completed"},
        {"timestamp": "2024-03-29 10:57:29", "level": "INFO", "message": "Thumbnail generated for image ID: IMG_4521"},
        {"timestamp": "2024-03-29 10:58:45", "level": "WARNING", "message": "Concurrent modification detected - applying merge strategy"},
        {"timestamp": "2024-03-29 10:59:03", "level": "INFO", "message": "Subscription renewed for user 9201"},
        {"timestamp": "2024-03-29 11:00:14", "level": "INFO", "message": "Audit log entry created - action: admin_access"},
        {"timestamp": "2024-03-29 11:01:37", "level": "ERROR", "message": "Failed to acquire distributed lock - timeout"},
        {"timestamp": "2024-03-29 11:02:22", "level": "INFO", "message": "Invoice generated - invoice ID: INV_7743"},
        {"timestamp": "2024-03-29 11:03:49", "level": "INFO", "message": "User preferences synchronized across devices"},
        {"timestamp": "2024-03-29 11:04:11", "level": "WARNING", "message": "Memory leak suspected in module: data_processor"},
        {"timestamp": "2024-03-29 11:05:28", "level": "INFO", "message": "Batch processing completed - 1200 items processed"},
        {"timestamp": "2024-03-29 11:06:53", "level": "INFO", "message": "Access granted to resource - resource ID: RES_3321"},
        {"timestamp": "2024-03-29 11:07:16", "level": "ERROR", "message": "Serialization failed - unsupported data type"},
        {"timestamp": "2024-03-29 11:08:41", "level": "INFO", "message": "Deployment initiated - version: 2.4.1"},
        {"timestamp": "2024-03-29 11:09:05", "level": "INFO", "message": "Cache hit ratio: 94.2%"},
        {"timestamp": "2024-03-29 11:10:27", "level": "WARNING", "message": "Request queue backlog - 234 pending requests"},
        {"timestamp": "2024-03-29 11:11:58", "level": "INFO", "message": "OAuth token refreshed for user 1122"},
        {"timestamp": "2024-03-29 11:12:14", "level": "INFO", "message": "Metrics exported to monitoring system"},
        {"timestamp": "2024-03-29 11:13:42", "level": "ERROR", "message": "Connection refused - service unavailable"},
        {"timestamp": "2024-03-29 11:14:09", "level": "INFO", "message": "Tag added to resource - tag: production"},
        {"timestamp": "2024-03-29 11:15:31", "level": "INFO", "message": "Geolocation lookup completed - country: India"},
        {"timestamp": "2024-03-29 11:16:47", "level": "WARNING", "message": "Anomaly detected in traffic pattern"},
        {"timestamp": "2024-03-29 11:17:23", "level": "INFO", "message": "Rollback completed successfully"},
        {"timestamp": "2024-03-29 11:18:36", "level": "INFO", "message": "Backup verified - integrity check passed"},
        {"timestamp": "2024-03-29 11:19:51", "level": "ERROR", "message": "JSON parse error - malformed request body"},
        {"timestamp": "2024-03-29 11:20:08", "level": "INFO", "message": "Circuit breaker opened for service: payment_gateway"},
        {"timestamp": "2024-03-29 11:21:29", "level": "INFO", "message": "Template rendered - template: welcome_email.html"},
        {"timestamp": "2024-03-29 11:22:42", "level": "WARNING", "message": "Retry limit exceeded for job ID: JOB_8821"},
        {"timestamp": "2024-03-29 11:23:15", "level": "INFO", "message": "User 4455 added to group: premium_users"},
        {"timestamp": "2024-03-29 11:24:38", "level": "INFO", "message": "Archive created - size: 120MB"},
        {"timestamp": "2024-03-29 11:25:04", "level": "ERROR", "message": "Permission denied - insufficient privileges"}
    ]
    
    return raw_logs, broken_parser_logic, ground_truth


def get_medium_task():
    """
    Scenario: Missing Fields / Null Pointers
    
    A new 'user_agent' field was added to the logging format, but many services
    haven't updated yet, so it's often missing. The broken parser crashes when
    this field is absent.
    """
    
    # Generate 60 realistic logs - some with user_agent, some without
    raw_logs = """2024-03-29 14:00:12 [INFO] user=alice action=login ip=203.0.113.45 user_agent=Mozilla/5.0(Windows NT 10.0)
2024-03-29 14:01:33 [INFO] user=bob action=view_page ip=198.51.100.22
2024-03-29 14:02:47 [ERROR] user=charlie action=upload_file ip=192.0.2.101 user_agent=Chrome/122.0.0.0
2024-03-29 14:03:18 [WARNING] user=diana action=api_call ip=203.0.113.78
2024-03-29 14:04:52 [INFO] user=eve action=logout ip=198.51.100.5 user_agent=Safari/17.3
2024-03-29 14:05:29 [INFO] user=frank action=search ip=192.0.2.88
2024-03-29 14:06:41 [ERROR] user=grace action=payment_failed ip=203.0.113.12 user_agent=Edge/121.0.0.0
2024-03-29 14:07:15 [INFO] user=henry action=profile_update ip=198.51.100.67
2024-03-29 14:08:38 [INFO] user=iris action=download ip=192.0.2.143 user_agent=Firefox/123.0
2024-03-29 14:09:02 [WARNING] user=jack action=rate_limit_hit ip=203.0.113.91
2024-03-29 14:10:27 [INFO] user=karen action=login ip=198.51.100.34 user_agent=Opera/107.0.0.0
2024-03-29 14:11:54 [ERROR] user=leo action=database_error ip=192.0.2.156
2024-03-29 14:12:19 [INFO] user=maria action=share ip=203.0.113.203 user_agent=Mozilla/5.0(Macintosh)
2024-03-29 14:13:45 [INFO] user=nathan action=comment ip=198.51.100.78
2024-03-29 14:14:08 [WARNING] user=olivia action=suspicious_activity ip=192.0.2.211 user_agent=Chrome/122.0.0.0
2024-03-29 14:15:33 [INFO] user=paul action=create_post ip=203.0.113.89
2024-03-29 14:16:51 [INFO] user=quinn action=like ip=198.51.100.112 user_agent=Safari/17.2
2024-03-29 14:17:26 [ERROR] user=rachel action=permission_denied ip=192.0.2.34
2024-03-29 14:18:49 [INFO] user=steve action=export_data ip=203.0.113.145 user_agent=Firefox/122.0
2024-03-29 14:19:14 [INFO] user=tina action=settings_change ip=198.51.100.201
2024-03-29 14:20:37 [WARNING] user=uma action=password_attempt ip=192.0.2.78 user_agent=Edge/120.0.0.0
2024-03-29 14:21:55 [INFO] user=victor action=invite_sent ip=203.0.113.56
2024-03-29 14:22:21 [INFO] user=wendy action=subscription ip=198.51.100.133 user_agent=Chrome/123.0.0.0
2024-03-29 14:23:48 [ERROR] user=xander action=timeout ip=192.0.2.167
2024-03-29 14:24:12 [INFO] user=yara action=delete_account ip=203.0.113.99 user_agent=Safari/17.1
2024-03-29 14:25:39 [INFO] user=zane action=login ip=198.51.100.45
2024-03-29 14:26:03 [WARNING] user=amy action=quota_exceeded ip=192.0.2.221 user_agent=Opera/106.0.0.0
2024-03-29 14:27:28 [INFO] user=brian action=tag_added ip=203.0.113.178
2024-03-29 14:28:54 [INFO] user=cathy action=filter_applied ip=198.51.100.87 user_agent=Firefox/121.0
2024-03-29 14:29:17 [ERROR] user=derek action=invalid_token ip=192.0.2.134
2024-03-29 14:30:42 [INFO] user=elena action=notification_sent ip=203.0.113.223 user_agent=Chrome/122.0.0.0
2024-03-29 14:31:09 [INFO] user=fred action=archive ip=198.51.100.156
2024-03-29 14:32:35 [WARNING] user=gina action=deprecated_api ip=192.0.2.89 user_agent=Safari/16.6
2024-03-29 14:33:51 [INFO] user=hugo action=bookmark ip=203.0.113.67
2024-03-29 14:34:18 [INFO] user=ivy action=calendar_sync ip=198.51.100.234 user_agent=Edge/122.0.0.0
2024-03-29 14:35:44 [ERROR] user=james action=conflict ip=192.0.2.45
2024-03-29 14:36:07 [INFO] user=kate action=theme_changed ip=203.0.113.134 user_agent=Opera/108.0.0.0
2024-03-29 14:37:29 [INFO] user=luke action=report_generated ip=198.51.100.78
2024-03-29 14:38:56 [WARNING] user=mia action=storage_warning ip=192.0.2.198 user_agent=Chrome/121.0.0.0
2024-03-29 14:39:23 [INFO] user=nick action=integration_enabled ip=203.0.113.245
2024-03-29 14:40:48 [INFO] user=oprah action=webhook_configured ip=198.51.100.91 user_agent=Firefox/123.0
2024-03-29 14:41:15 [ERROR] user=pete action=validation_failed ip=192.0.2.112
2024-03-29 14:42:37 [INFO] user=queenie action=template_saved ip=203.0.113.167 user_agent=Safari/17.4
2024-03-29 14:43:02 [INFO] user=ryan action=badge_earned ip=198.51.100.223
2024-03-29 14:44:29 [WARNING] user=sam action=version_mismatch ip=192.0.2.156 user_agent=Edge/123.0.0.0
2024-03-29 14:45:54 [INFO] user=tracy action=plugin_installed ip=203.0.113.89
2024-03-29 14:46:18 [INFO] user=ursula action=automation_run ip=198.51.100.134 user_agent=Chrome/123.0.0.0
2024-03-29 14:47:43 [ERROR] user=vince action=deserialization_error ip=192.0.2.78
2024-03-29 14:48:11 [INFO] user=willow action=backup_created ip=203.0.113.201 user_agent=Opera/107.0.0.0
2024-03-29 14:49:36 [INFO] user=xavier action=analytics_enabled ip=198.51.100.167
2024-03-29 14:50:59 [WARNING] user=yvonne action=ssl_warning ip=192.0.2.234 user_agent=Safari/17.0
2024-03-29 14:51:24 [INFO] user=zachary action=feature_toggled ip=203.0.113.112
2024-03-29 14:52:47 [INFO] user=anna action=oauth_linked ip=198.51.100.45 user_agent=Firefox/122.0
2024-03-29 14:53:13 [ERROR] user=ben action=circuit_break ip=192.0.2.189
2024-03-29 14:54:38 [INFO] user=clara action=import_completed ip=203.0.113.156 user_agent=Chrome/122.0.0.0
2024-03-29 14:55:02 [INFO] user=david action=category_created ip=198.51.100.78
2024-03-29 14:56:27 [WARNING] user=emma action=concurrent_session ip=192.0.2.123 user_agent=Edge/121.0.0.0
2024-03-29 14:57:51 [INFO] user=finn action=schedule_updated ip=203.0.113.234
2024-03-29 14:58:16 [INFO] user=greta action=role_assigned ip=198.51.100.201 user_agent=Safari/17.3
2024-03-29 14:59:42 [ERROR] user=hank action=resource_exhausted ip=192.0.2.67"""

    # The BROKEN parser - crashes when user_agent is missing
    def broken_parser_logic(log_line):
        """
        This parser expects user_agent to ALWAYS be present.
        It will crash (or return error) when it's missing.
        """
        pattern = r'^(\S+ \S+) \[(\w+)\] user=(\w+) action=(\w+) ip=([\d.]+)(?: user_agent=(.+))?$'
        match = re.match(pattern, log_line.strip())
        
        if match:
            timestamp, level, user, action, ip, user_agent = match.groups()
            
            # BROKEN: This assumes user_agent is never None
            # In real buggy code, this might be: user_agent.strip() which would crash
            if user_agent is None:
                # Simulating a crash/failure when user_agent is missing
                return {
                    "error": "NullPointerException: user_agent field is required",
                    "parsed": False
                }
            
            return {
                "timestamp": timestamp,
                "level": level,
                "user": user,
                "action": action,
                "ip": ip,
                "user_agent": user_agent,
                "parsed": True
            }
        else:
            return {
                "error": "Failed to parse log format",
                "parsed": False
            }
    
    # Ground truth - what the logs SHOULD look like (with user_agent as None when missing)
    ground_truth = [
        {"timestamp": "2024-03-29 14:00:12", "level": "INFO", "user": "alice", "action": "login", "ip": "203.0.113.45", "user_agent": "Mozilla/5.0(Windows NT 10.0)"},
        {"timestamp": "2024-03-29 14:01:33", "level": "INFO", "user": "bob", "action": "view_page", "ip": "198.51.100.22", "user_agent": None},
        {"timestamp": "2024-03-29 14:02:47", "level": "ERROR", "user": "charlie", "action": "upload_file", "ip": "192.0.2.101", "user_agent": "Chrome/122.0.0.0"},
        {"timestamp": "2024-03-29 14:03:18", "level": "WARNING", "user": "diana", "action": "api_call", "ip": "203.0.113.78", "user_agent": None},
        {"timestamp": "2024-03-29 14:04:52", "level": "INFO", "user": "eve", "action": "logout", "ip": "198.51.100.5", "user_agent": "Safari/17.3"},
        {"timestamp": "2024-03-29 14:05:29", "level": "INFO", "user": "frank", "action": "search", "ip": "192.0.2.88", "user_agent": None},
        {"timestamp": "2024-03-29 14:06:41", "level": "ERROR", "user": "grace", "action": "payment_failed", "ip": "203.0.113.12", "user_agent": "Edge/121.0.0.0"},
        {"timestamp": "2024-03-29 14:07:15", "level": "INFO", "user": "henry", "action": "profile_update", "ip": "198.51.100.67", "user_agent": None},
        {"timestamp": "2024-03-29 14:08:38", "level": "INFO", "user": "iris", "action": "download", "ip": "192.0.2.143", "user_agent": "Firefox/123.0"},
        {"timestamp": "2024-03-29 14:09:02", "level": "WARNING", "user": "jack", "action": "rate_limit_hit", "ip": "203.0.113.91", "user_agent": None},
        {"timestamp": "2024-03-29 14:10:27", "level": "INFO", "user": "karen", "action": "login", "ip": "198.51.100.34", "user_agent": "Opera/107.0.0.0"},
        {"timestamp": "2024-03-29 14:11:54", "level": "ERROR", "user": "leo", "action": "database_error", "ip": "192.0.2.156", "user_agent": None},
        {"timestamp": "2024-03-29 14:12:19", "level": "INFO", "user": "maria", "action": "share", "ip": "203.0.113.203", "user_agent": "Mozilla/5.0(Macintosh)"},
        {"timestamp": "2024-03-29 14:13:45", "level": "INFO", "user": "nathan", "action": "comment", "ip": "198.51.100.78", "user_agent": None},
        {"timestamp": "2024-03-29 14:14:08", "level": "WARNING", "user": "olivia", "action": "suspicious_activity", "ip": "192.0.2.211", "user_agent": "Chrome/122.0.0.0"},
        {"timestamp": "2024-03-29 14:15:33", "level": "INFO", "user": "paul", "action": "create_post", "ip": "203.0.113.89", "user_agent": None},
        {"timestamp": "2024-03-29 14:16:51", "level": "INFO", "user": "quinn", "action": "like", "ip": "198.51.100.112", "user_agent": "Safari/17.2"},
        {"timestamp": "2024-03-29 14:17:26", "level": "ERROR", "user": "rachel", "action": "permission_denied", "ip": "192.0.2.34", "user_agent": None},
        {"timestamp": "2024-03-29 14:18:49", "level": "INFO", "user": "steve", "action": "export_data", "ip": "203.0.113.145", "user_agent": "Firefox/122.0"},
        {"timestamp": "2024-03-29 14:19:14", "level": "INFO", "user": "tina", "action": "settings_change", "ip": "198.51.100.201", "user_agent": None},
        {"timestamp": "2024-03-29 14:20:37", "level": "WARNING", "user": "uma", "action": "password_attempt", "ip": "192.0.2.78", "user_agent": "Edge/120.0.0.0"},
        {"timestamp": "2024-03-29 14:21:55", "level": "INFO", "user": "victor", "action": "invite_sent", "ip": "203.0.113.56", "user_agent": None},
        {"timestamp": "2024-03-29 14:22:21", "level": "INFO", "user": "wendy", "action": "subscription", "ip": "198.51.100.133", "user_agent": "Chrome/123.0.0.0"},
        {"timestamp": "2024-03-29 14:23:48", "level": "ERROR", "user": "xander", "action": "timeout", "ip": "192.0.2.167", "user_agent": None},
        {"timestamp": "2024-03-29 14:24:12", "level": "INFO", "user": "yara", "action": "delete_account", "ip": "203.0.113.99", "user_agent": "Safari/17.1"},
        {"timestamp": "2024-03-29 14:25:39", "level": "INFO", "user": "zane", "action": "login", "ip": "198.51.100.45", "user_agent": None},
        {"timestamp": "2024-03-29 14:26:03", "level": "WARNING", "user": "amy", "action": "quota_exceeded", "ip": "192.0.2.221", "user_agent": "Opera/106.0.0.0"},
        {"timestamp": "2024-03-29 14:27:28", "level": "INFO", "user": "brian", "action": "tag_added", "ip": "203.0.113.178", "user_agent": None},
        {"timestamp": "2024-03-29 14:28:54", "level": "INFO", "user": "cathy", "action": "filter_applied", "ip": "198.51.100.87", "user_agent": "Firefox/121.0"},
        {"timestamp": "2024-03-29 14:29:17", "level": "ERROR", "user": "derek", "action": "invalid_token", "ip": "192.0.2.134", "user_agent": None},
        {"timestamp": "2024-03-29 14:30:42", "level": "INFO", "user": "elena", "action": "notification_sent", "ip": "203.0.113.223", "user_agent": "Chrome/122.0.0.0"},
        {"timestamp": "2024-03-29 14:31:09", "level": "INFO", "user": "fred", "action": "archive", "ip": "198.51.100.156", "user_agent": None},
        {"timestamp": "2024-03-29 14:32:35", "level": "WARNING", "user": "gina", "action": "deprecated_api", "ip": "192.0.2.89", "user_agent": "Safari/16.6"},
        {"timestamp": "2024-03-29 14:33:51", "level": "INFO", "user": "hugo", "action": "bookmark", "ip": "203.0.113.67", "user_agent": None},
        {"timestamp": "2024-03-29 14:34:18", "level": "INFO", "user": "ivy", "action": "calendar_sync", "ip": "198.51.100.234", "user_agent": "Edge/122.0.0.0"},
        {"timestamp": "2024-03-29 14:35:44", "level": "ERROR", "user": "james", "action": "conflict", "ip": "192.0.2.45", "user_agent": None},
        {"timestamp": "2024-03-29 14:36:07", "level": "INFO", "user": "kate", "action": "theme_changed", "ip": "203.0.113.134", "user_agent": "Opera/108.0.0.0"},
        {"timestamp": "2024-03-29 14:37:29", "level": "INFO", "user": "luke", "action": "report_generated", "ip": "198.51.100.78", "user_agent": None},
        {"timestamp": "2024-03-29 14:38:56", "level": "WARNING", "user": "mia", "action": "storage_warning", "ip": "192.0.2.198", "user_agent": "Chrome/121.0.0.0"},
        {"timestamp": "2024-03-29 14:39:23", "level": "INFO", "user": "nick", "action": "integration_enabled", "ip": "203.0.113.245", "user_agent": None},
        {"timestamp": "2024-03-29 14:40:48", "level": "INFO", "user": "oprah", "action": "webhook_configured", "ip": "198.51.100.91", "user_agent": "Firefox/123.0"},
        {"timestamp": "2024-03-29 14:41:15", "level": "ERROR", "user": "pete", "action": "validation_failed", "ip": "192.0.2.112", "user_agent": None},
        {"timestamp": "2024-03-29 14:42:37", "level": "INFO", "user": "queenie", "action": "template_saved", "ip": "203.0.113.167", "user_agent": "Safari/17.4"},
        {"timestamp": "2024-03-29 14:43:02", "level": "INFO", "user": "ryan", "action": "badge_earned", "ip": "198.51.100.223", "user_agent": None},
        {"timestamp": "2024-03-29 14:44:29", "level": "WARNING", "user": "sam", "action": "version_mismatch", "ip": "192.0.2.156", "user_agent": "Edge/123.0.0.0"},
        {"timestamp": "2024-03-29 14:45:54", "level": "INFO", "user": "tracy", "action": "plugin_installed", "ip": "203.0.113.89", "user_agent": None},
        {"timestamp": "2024-03-29 14:46:18", "level": "INFO", "user": "ursula", "action": "automation_run", "ip": "198.51.100.134", "user_agent": "Chrome/123.0.0.0"},
        {"timestamp": "2024-03-29 14:47:43", "level": "ERROR", "user": "vince", "action": "deserialization_error", "ip": "192.0.2.78", "user_agent": None},
        {"timestamp": "2024-03-29 14:48:11", "level": "INFO", "user": "willow", "action": "backup_created", "ip": "203.0.113.201", "user_agent": "Opera/107.0.0.0"},
        {"timestamp": "2024-03-29 14:49:36", "level": "INFO", "user": "xavier", "action": "analytics_enabled", "ip": "198.51.100.167", "user_agent": None},
        {"timestamp": "2024-03-29 14:50:59", "level": "WARNING", "user": "yvonne", "action": "ssl_warning", "ip": "192.0.2.234", "user_agent": "Safari/17.0"},
        {"timestamp": "2024-03-29 14:51:24", "level": "INFO", "user": "zachary", "action": "feature_toggled", "ip": "203.0.113.112", "user_agent": None},
        {"timestamp": "2024-03-29 14:52:47", "level": "INFO", "user": "anna", "action": "oauth_linked", "ip": "198.51.100.45", "user_agent": "Firefox/122.0"},
        {"timestamp": "2024-03-29 14:53:13", "level": "ERROR", "user": "ben", "action": "circuit_break", "ip": "192.0.2.189", "user_agent": None},
        {"timestamp": "2024-03-29 14:54:38", "level": "INFO", "user": "clara", "action": "import_completed", "ip": "203.0.113.156", "user_agent": "Chrome/122.0.0.0"},
        {"timestamp": "2024-03-29 14:55:02", "level": "INFO", "user": "david", "action": "category_created", "ip": "198.51.100.78", "user_agent": None},
        {"timestamp": "2024-03-29 14:56:27", "level": "WARNING", "user": "emma", "action": "concurrent_session", "ip": "192.0.2.123", "user_agent": "Edge/121.0.0.0"},
        {"timestamp": "2024-03-29 14:57:51", "level": "INFO", "user": "finn", "action": "schedule_updated", "ip": "203.0.113.234", "user_agent": None},
        {"timestamp": "2024-03-29 14:58:16", "level": "INFO", "user": "greta", "action": "role_assigned", "ip": "198.51.100.201", "user_agent": "Safari/17.3"},
        {"timestamp": "2024-03-29 14:59:42", "level": "ERROR", "user": "hank", "action": "resource_exhausted", "ip": "192.0.2.67", "user_agent": None}
    ]
    
    return raw_logs, broken_parser_logic, ground_truth


def get_hard_task():
    """
    Scenario: Multi-line Log Corruption
    
    Java stack traces (and similar multi-line errors) are being split into separate 
    log entries instead of being grouped as a single event. The broken parser 
    treats each line independently.
    """
    
    # Generate logs with multi-line stack traces intermixed with normal logs
    raw_logs = """2024-03-29 16:00:15 [INFO] Application started successfully
2024-03-29 16:01:42 [INFO] Processing batch job - ID: BATCH_001
2024-03-29 16:02:33 [ERROR] Exception in thread "worker-3"
    java.lang.NullPointerException: Cannot invoke "User.getEmail()" because "user" is null
        at com.example.service.UserService.sendNotification(UserService.java:145)
        at com.example.handler.NotificationHandler.process(NotificationHandler.java:67)
        at com.example.worker.WorkerThread.run(WorkerThread.java:89)
2024-03-29 16:03:21 [INFO] Notification queue processed - 234 messages
2024-03-29 16:04:56 [WARNING] High memory usage - 4.2GB / 8GB used
2024-03-29 16:05:38 [ERROR] Database connection failed
    java.sql.SQLException: Connection timeout after 30000ms
        at com.mysql.jdbc.ConnectionImpl.createNewIO(ConnectionImpl.java:2284)
        at com.mysql.jdbc.ConnectionImpl.<init>(ConnectionImpl.java:795)
        at com.mysql.jdbc.JDBC4Connection.<init>(JDBC4Connection.java:44)
        at com.example.db.ConnectionPool.getConnection(ConnectionPool.java:112)
2024-03-29 16:06:12 [INFO] Retrying database connection - attempt 1/3
2024-03-29 16:07:29 [INFO] Connection successful
2024-03-29 16:08:45 [ERROR] Failed to parse JSON payload
    com.fasterxml.jackson.core.JsonParseException: Unexpected character ('}' (code 125))
        at [Source: (String)"{"data":{"user":}}"; line: 1, column: 20]
        at com.fasterxml.jackson.core.JsonParser._constructError(JsonParser.java:2337)
        at com.fasterxml.jackson.databind.ObjectMapper.readValue(ObjectMapper.java:3614)
        at com.example.api.RequestHandler.parseBody(RequestHandler.java:201)
2024-03-29 16:09:17 [WARNING] API rate limit exceeded for client: CLIENT_XYZ
2024-03-29 16:10:33 [INFO] Cache eviction completed - 1200 entries removed
2024-03-29 16:11:58 [ERROR] Payment processing failed
    com.stripe.exception.CardException: Your card was declined
        at com.stripe.net.LiveStripeResponseGetter.request(LiveStripeResponseGetter.java:200)
        at com.stripe.model.Charge.create(Charge.java:156)
        at com.example.payment.PaymentService.processPayment(PaymentService.java:89)
        at com.example.checkout.CheckoutController.finalize(CheckoutController.java:234)
2024-03-29 16:12:41 [INFO] Order cancelled - order ID: ORD_5432
2024-03-29 16:13:19 [INFO] Backup scheduled - next run: 2024-03-30 02:00:00
2024-03-29 16:14:52 [ERROR] File upload validation failed
    java.io.IOException: File size exceeds maximum allowed (10MB)
        at com.example.upload.FileValidator.validate(FileValidator.java:78)
        at com.example.controller.UploadController.handleUpload(UploadController.java:123)
        at sun.reflect.NativeMethodAccessorImpl.invoke0(Native Method)
2024-03-29 16:15:27 [WARNING] Deprecated endpoint accessed - /api/v1/users (use /api/v2/users)
2024-03-29 16:16:43 [INFO] Session cleanup completed - 45 expired sessions removed
2024-03-29 16:17:11 [ERROR] Authentication service unavailable
    java.net.ConnectException: Connection refused (Connection refused)
        at java.net.PlainSocketImpl.socketConnect(Native Method)
        at java.net.AbstractPlainSocketImpl.doConnect(AbstractPlainSocketImpl.java:350)
        at com.example.auth.AuthClient.authenticate(AuthClient.java:156)
2024-03-29 16:18:36 [INFO] Fallback authentication used - local credentials
2024-03-29 16:19:08 [INFO] Report generation started - type: MONTHLY_SUMMARY
2024-03-29 16:20:22 [ERROR] Template rendering failed
    org.thymeleaf.exceptions.TemplateInputException: Error resolving template "invoice"
        at org.thymeleaf.TemplateEngine.process(TemplateEngine.java:1104)
        at com.example.template.TemplateService.render(TemplateService.java:67)
        at com.example.report.ReportGenerator.generate(ReportGenerator.java:145)
2024-03-29 16:21:47 [WARNING] Circuit breaker opened for service: external-api
2024-03-29 16:22:13 [INFO] Health check passed - all systems operational
2024-03-29 16:23:39 [ERROR] Scheduler execution failed
    java.util.concurrent.RejectedExecutionException: Task rejected from pool
        at java.util.concurrent.ThreadPoolExecutor$AbortPolicy.rejectedExecution(ThreadPoolExecutor.java:2063)
        at java.util.concurrent.ThreadPoolExecutor.reject(ThreadPoolExecutor.java:830)
        at com.example.scheduler.TaskScheduler.schedule(TaskScheduler.java:201)
2024-03-29 16:24:05 [INFO] Thread pool expanded - new size: 50
2024-03-29 16:25:28 [INFO] Data export completed - 50000 records exported
2024-03-29 16:26:51 [ERROR] Serialization failed
    com.fasterxml.jackson.databind.exc.InvalidDefinitionException: No serializer found for class
        at com.fasterxml.jackson.databind.SerializerProvider.reportBadDefinition(SerializerProvider.java:1277)
        at com.fasterxml.jackson.databind.ObjectMapper.writeValueAsString(ObjectMapper.java:3645)
        at com.example.api.ResponseBuilder.toJson(ResponseBuilder.java:89)
2024-03-29 16:27:19 [WARNING] Security scan detected - IP: 203.0.113.123
2024-03-29 16:28:44 [INFO] IP blocked for 24 hours
2024-03-29 16:29:11 [INFO] Deployment started - version: 3.2.1
2024-03-29 16:30:37 [ERROR] Migration script failed
    org.flywaydb.core.api.FlywayException: Migration V3_2__add_index failed
        at org.flywaydb.core.internal.command.DbMigrate.doMigrate(DbMigrate.java:345)
        at com.example.migration.DatabaseMigrator.migrate(DatabaseMigrator.java:112)
2024-03-29 16:31:02 [INFO] Rollback initiated
2024-03-29 16:32:28 [INFO] Rollback completed successfully - reverted to version 3.2.0"""

    # The BROKEN parser - treats each line as a separate log entry
    def broken_parser_logic(log_line):
        """
        This parser treats EVERY line as an independent log.
        Multi-line stack traces get fragmented into separate entries.
        """
        # Pattern only matches lines starting with timestamp
        pattern = r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \[(\w+)\] (.+)$'
        match = re.match(pattern, log_line.strip())
        
        if match:
            timestamp, level, message = match.groups()
            return {
                "timestamp": timestamp,
                "level": level,
                "message": message,
                "parsed": True
            }
        else:
            # Lines without timestamps (stack trace continuation lines)
            # get treated as "unparseable" or stored as fragments
            return {
                "timestamp": None,
                "level": "UNKNOWN",
                "message": log_line.strip(),
                "parsed": False,
                "error": "Missing timestamp - orphaned log line"
            }
    
    # Ground truth - stack traces should be grouped as single events
    ground_truth = [
        {
            "timestamp": "2024-03-29 16:00:15",
            "level": "INFO",
            "message": "Application started successfully"
        },
        {
            "timestamp": "2024-03-29 16:01:42",
            "level": "INFO",
            "message": "Processing batch job - ID: BATCH_001"
        },
        {
            "timestamp": "2024-03-29 16:02:33",
            "level": "ERROR",
            "message": "Exception in thread \"worker-3\"\n    java.lang.NullPointerException: Cannot invoke \"User.getEmail()\" because \"user\" is null\n        at com.example.service.UserService.sendNotification(UserService.java:145)\n        at com.example.handler.NotificationHandler.process(NotificationHandler.java:67)\n        at com.example.worker.WorkerThread.run(WorkerThread.java:89)"
        },
        {
            "timestamp": "2024-03-29 16:03:21",
            "level": "INFO",
            "message": "Notification queue processed - 234 messages"
        },
        {
            "timestamp": "2024-03-29 16:04:56",
            "level": "WARNING",
            "message": "High memory usage - 4.2GB / 8GB used"
        },
        {
            "timestamp": "2024-03-29 16:05:38",
            "level": "ERROR",
            "message": "Database connection failed\n    java.sql.SQLException: Connection timeout after 30000ms\n        at com.mysql.jdbc.ConnectionImpl.createNewIO(ConnectionImpl.java:2284)\n        at com.mysql.jdbc.ConnectionImpl.<init>(ConnectionImpl.java:795)\n        at com.mysql.jdbc.JDBC4Connection.<init>(JDBC4Connection.java:44)\n        at com.example.db.ConnectionPool.getConnection(ConnectionPool.java:112)"
        },
        {
            "timestamp": "2024-03-29 16:06:12",
            "level": "INFO",
            "message": "Retrying database connection - attempt 1/3"
        },
        {
            "timestamp": "2024-03-29 16:07:29",
            "level": "INFO",
            "message": "Connection successful"
        },
        {
            "timestamp": "2024-03-29 16:08:45",
            "level": "ERROR",
            "message": "Failed to parse JSON payload\n    com.fasterxml.jackson.core.JsonParseException: Unexpected character ('}' (code 125))\n        at [Source: (String)\"{\"data\":{\"user\":{}}}\"; line: 1, column: 20]\n        at com.fasterxml.jackson.core.JsonParser._constructError(JsonParser.java:2337)\n        at com.fasterxml.jackson.databind.ObjectMapper.readValue(ObjectMapper.java:3614)\n        at com.example.api.RequestHandler.parseBody(RequestHandler.java:201)"
        },
        {
            "timestamp": "2024-03-29 16:09:17",
            "level": "WARNING",
            "message": "API rate limit exceeded for client: CLIENT_XYZ"
        },
        {
            "timestamp": "2024-03-29 16:10:33",
            "level": "INFO",
            "message": "Cache eviction completed - 1200 entries removed"
        },
        {
            "timestamp": "2024-03-29 16:11:58",
            "level": "ERROR",
            "message": "Payment processing failed\n    com.stripe.exception.CardException: Your card was declined\n        at com.stripe.net.LiveStripeResponseGetter.request(LiveStripeResponseGetter.java:200)\n        at com.stripe.model.Charge.create(Charge.java:156)\n        at com.example.payment.PaymentService.processPayment(PaymentService.java:89)\n        at com.example.checkout.CheckoutController.finalize(CheckoutController.java:234)"
        },
        {
            "timestamp": "2024-03-29 16:12:41",
            "level": "INFO",
            "message": "Order cancelled - order ID: ORD_5432"
        },
        {
            "timestamp": "2024-03-29 16:13:19",
            "level": "INFO",
            "message": "Backup scheduled - next run: 2024-03-30 02:00:00"
        },
        {
            "timestamp": "2024-03-29 16:14:52",
            "level": "ERROR",
            "message": "File upload validation failed\n    java.io.IOException: File size exceeds maximum allowed (10MB)\n        at com.example.upload.FileValidator.validate(FileValidator.java:78)\n        at com.example.controller.UploadController.handleUpload(UploadController.java:123)\n        at sun.reflect.NativeMethodAccessorImpl.invoke0(Native Method)"
        },
        {
            "timestamp": "2024-03-29 16:15:27",
            "level": "WARNING",
            "message": "Deprecated endpoint accessed - /api/v1/users (use /api/v2/users)"
        },
        {
            "timestamp": "2024-03-29 16:16:43",
            "level": "INFO",
            "message": "Session cleanup completed - 45 expired sessions removed"
        },
        {
            "timestamp": "2024-03-29 16:17:11",
            "level": "ERROR",
            "message": "Authentication service unavailable\n    java.net.ConnectException: Connection refused (Connection refused)\n        at java.net.PlainSocketImpl.socketConnect(Native Method)\n        at java.net.AbstractPlainSocketImpl.doConnect(AbstractPlainSocketImpl.java:350)\n        at com.example.auth.AuthClient.authenticate(AuthClient.java:156)"
        },
        {
            "timestamp": "2024-03-29 16:18:36",
            "level": "INFO",
            "message": "Fallback authentication used - local credentials"
        },
        {
            "timestamp": "2024-03-29 16:19:08",
            "level": "INFO",
            "message": "Report generation started - type: MONTHLY_SUMMARY"
        },
        {
            "timestamp": "2024-03-29 16:20:22",
            "level": "ERROR",
            "message": "Template rendering failed\n    org.thymeleaf.exceptions.TemplateInputException: Error resolving template \"invoice\"\n        at org.thymeleaf.TemplateEngine.process(TemplateEngine.java:1104)\n        at com.example.template.TemplateService.render(TemplateService.java:67)\n        at com.example.report.ReportGenerator.generate(ReportGenerator.java:145)"
        },
        {
            "timestamp": "2024-03-29 16:21:47",
            "level": "WARNING",
            "message": "Circuit breaker opened for service: external-api"
        },
        {
            "timestamp": "2024-03-29 16:22:13",
            "level": "INFO",
            "message": "Health check passed - all systems operational"
        },
        {
            "timestamp": "2024-03-29 16:23:39",
            "level": "ERROR",
            "message": "Scheduler execution failed\n    java.util.concurrent.RejectedExecutionException: Task rejected from pool\n        at java.util.concurrent.ThreadPoolExecutor$AbortPolicy.rejectedExecution(ThreadPoolExecutor.java:2063)\n        at java.util.concurrent.ThreadPoolExecutor.reject(ThreadPoolExecutor.java:830)\n        at com.example.scheduler.TaskScheduler.schedule(TaskScheduler.java:201)"
        },
        {
            "timestamp": "2024-03-29 16:24:05",
            "level": "INFO",
            "message": "Thread pool expanded - new size: 50"
        },
        {
            "timestamp": "2024-03-29 16:25:28",
            "level": "INFO",
            "message": "Data export completed - 50000 records exported"
        },
        {
            "timestamp": "2024-03-29 16:26:51",
            "level": "ERROR",
            "message": "Serialization failed\n    com.fasterxml.jackson.databind.exc.InvalidDefinitionException: No serializer found for class\n        at com.fasterxml.jackson.databind.SerializerProvider.reportBadDefinition(SerializerProvider.java:1277)\n        at com.fasterxml.jackson.databind.ObjectMapper.writeValueAsString(ObjectMapper.java:3645)\n        at com.example.api.ResponseBuilder.toJson(ResponseBuilder.java:89)"
        },
        {
            "timestamp": "2024-03-29 16:27:19",
            "level": "WARNING",
            "message": "Security scan detected - IP: 203.0.113.123"
        },
        {
            "timestamp": "2024-03-29 16:28:44",
            "level": "INFO",
            "message": "IP blocked for 24 hours"
        },
        {
            "timestamp": "2024-03-29 16:29:11",
            "level": "INFO",
            "message": "Deployment started - version: 3.2.1"
        },
        {
            "timestamp": "2024-03-29 16:30:37",
            "level": "ERROR",
            "message": "Migration script failed\n    org.flywaydb.core.api.FlywayException: Migration V3_2__add_index failed\n        at org.flywaydb.core.internal.command.DbMigrate.doMigrate(DbMigrate.java:345)\n        at com.example.migration.DatabaseMigrator.migrate(DatabaseMigrator.java:112)"
        },
        {
            "timestamp": "2024-03-29 16:31:02",
            "level": "INFO",
            "message": "Rollback initiated"
        },
        {
            "timestamp": "2024-03-29 16:32:28",
            "level": "INFO",
            "message": "Rollback completed successfully - reverted to version 3.2.0"
        }
    ]
    
    return raw_logs, broken_parser_logic, ground_truth


import inspect
import textwrap

def get_task(difficulty: str):
    """
    Unified entry point required by env.py.

    Parameters
    ----------
    difficulty : str
        One of 'easy', 'medium', 'hard'.

    Returns
    -------
    tuple[list[str], str, list[dict]]
        raw_logs        — list of individual log line strings (one per element)
        broken_code_str — the broken parser as a plain Python source-code string
                          (defines a top-level `parse(line) -> dict` function)
        ground_truth    — list of correctly parsed record dicts
    """
    dispatch = {
        "easy":   get_easy_task,
        "medium": get_medium_task,
        "hard":   get_hard_task,
    }
    if difficulty not in dispatch:
        raise ValueError(
            f"Unknown difficulty '{difficulty}'. Choose from: {list(dispatch)}"
        )

    raw_logs_str, broken_parser_fn, ground_truth = dispatch[difficulty]()

    # ── Convert multiline string → list of lines ───────────────────────────
    raw_logs_list = [
        line for line in raw_logs_str.splitlines() if line.strip()
    ]

    # ── Extract the broken parser body and wrap it as a parse() function ───
    # tasks.py stores the broken logic as a nested function called
    # `broken_parser_logic`.  We extract its source, dedent it, and rename
    # the first `def` line to `def parse(line: str) -> dict:` so that
    # env.py's exec() sandbox can find it by the required name `parse`.
    raw_src = inspect.getsource(broken_parser_fn)
    src_lines = textwrap.dedent(raw_src).splitlines()

    # Replace whatever the function was called with the canonical name.
    renamed = []
    for line in src_lines:
        stripped = line.lstrip()
        if stripped.startswith("def ") and "broken_parser_logic" in stripped:
            indent = len(line) - len(stripped)
            renamed.append(" " * indent + "def parse(line: str) -> dict:")
        else:
            renamed.append(line)

    broken_code_str = "\n".join(renamed)

    return raw_logs_list, broken_code_str, ground_truth


# Test function to verify everything works
if __name__ == "__main__":
    print("=" * 80)
    print("TESTING EASY TASK")
    print("=" * 80)
    raw, parser, truth = get_easy_task()
    print(f"Raw logs length: {len(raw)} characters")
    print(f"Ground truth entries: {len(truth)}")
    print(f"First log: {raw.split(chr(10))[0]}")
    print(f"Broken parser test: {parser('29/03/2024 10:17:12 [WARNING] Test')}")
    print()
    
    print("=" * 80)
    print("TESTING MEDIUM TASK")
    print("=" * 80)
    raw, parser, truth = get_medium_task()
    print(f"Raw logs length: {len(raw)} characters")
    print(f"Ground truth entries: {len(truth)}")
    print(f"First log: {raw.split(chr(10))[0]}")
    print(f"Broken parser test (with UA): {parser('2024-03-29 14:00:12 [INFO] user=alice action=login ip=203.0.113.45 user_agent=Mozilla/5.0')}")
    print(f"Broken parser test (without UA): {parser('2024-03-29 14:01:33 [INFO] user=bob action=view_page ip=198.51.100.22')}")
    print()
    
    print("=" * 80)
    print("TESTING HARD TASK")
    print("=" * 80)
    raw, parser, truth = get_hard_task()
    print(f"Raw logs length: {len(raw)} characters")
    print(f"Ground truth entries: {len(truth)}")
    print(f"First normal log: {parser('2024-03-29 16:00:15 [INFO] Application started')}")
    print(f"Stack trace line: {parser('    at com.example.service.UserService.sendNotification(UserService.java:145)')}")
    
    print("\nAll tasks generated successfully!")