import smtplib
import time
import logging
from datetime import datetime
from email.mime.text import MIMEText

import config

logger = logging.getLogger("mailer")


class AlertManager:
    def __init__(self):
        self.last_alert_time = 0

    def send_alert(self, count, retries=1):
        now = time.time()

        if now - self.last_alert_time < config.ALERT_COOLDOWN_SECONDS:
            logger.info("Alert suppressed (cooldown active, count=%d).", count)
            return False

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        subject = "Occupancy Alert: Threshold Exceeded"
        body = (
            f"Occupancy threshold exceeded.\n\n"
            f"Detected count: {count}\n"
            f"Threshold: {config.OCCUPANCY_THRESHOLD}\n"
            f"Timestamp: {timestamp}\n"
        )

        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = config.SENDER_EMAIL
        msg["To"] = config.RECEIVER_EMAIL

        attempt = 0
        while attempt <= retries:
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as server:
                    server.starttls()
                    server.login(config.SENDER_EMAIL, config.SENDER_APP_PASSWORD)
                    server.sendmail(config.SENDER_EMAIL, config.RECEIVER_EMAIL, msg.as_string())

                self.last_alert_time = now
                logger.info("Alert email sent (count=%d) at %s", count, timestamp)
                return True

            except smtplib.SMTPAuthenticationError:
                # Bad credentials won't fix themselves on retry — fail fast.
                logger.error("Gmail authentication failed. Check ALERT_APP_PASSWORD.")
                return False

            except Exception as e:
                attempt += 1
                logger.warning("Alert email attempt %d failed: %s", attempt, e)
                time.sleep(2)

        logger.error("Failed to send alert email after %d attempts.", retries + 1)
        return False