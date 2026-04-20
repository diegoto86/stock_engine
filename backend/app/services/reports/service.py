import json
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import MarketRepository


class ReportService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def generate(self, report_type: str = "daily", send_email: bool = False) -> dict:
        generated_at = datetime.now(timezone.utc)
        opportunities = self.repo.list_latest_scores(limit=30)
        items = [
            {
                "symbol": ticker.symbol,
                "name": ticker.name,
                "composite_score": score.composite_score,
                "fundamental_score": score.fundamental_score,
                "technical_score": score.technical_score,
                "context_score": score.context_score,
                "action_label": score.action_label,
                "reasons": score.reasons,
            }
            for ticker, score in opportunities
        ]
        summary = {
            "generated_at": generated_at.isoformat(),
            "report_type": report_type,
            "top_opportunities": items[:10],
            "watchlist_candidates": [item for item in items if item["action_label"] == "watch_closely"][:10],
            "risky_drops": [item for item in items if item["action_label"] == "risky_drop"][:10],
        }
        report_dir = Path(settings.data_dir).resolve() / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = generated_at.strftime("%Y%m%d_%H%M%S")
        json_path = report_dir / f"{report_type}_{stamp}.json"
        html_path = report_dir / f"{report_type}_{stamp}.html"
        json_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        html_path.write_text(self._html(summary), encoding="utf-8")
        report = self.repo.create_report(report_type, generated_at, str(json_path), str(html_path), summary)
        email_preview = self._email_body(summary)
        email_status = "preview_only"
        if send_email and self.smtp_configured:
            self._send_email(f"stock_engine {report_type.title()} Report", email_preview)
            email_status = "sent"
        self.db.commit()
        return {"report_id": report.id, "summary": summary, "email_status": email_status, "email_preview": email_preview}

    @property
    def smtp_configured(self) -> bool:
        return all([settings.smtp_host, settings.smtp_from, settings.smtp_to]) and not str(settings.smtp_host).startswith("smtp.example")

    def _send_email(self, subject: str, body: str) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.smtp_from
        message["To"] = settings.smtp_to
        message.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
            smtp.starttls()
            if settings.smtp_user and settings.smtp_password:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)

    def _email_body(self, summary: dict) -> str:
        lines = [f"stock_engine {summary['report_type']} report", ""]
        for item in summary["top_opportunities"][:8]:
            lines.append(f"{item['symbol']}: {item['composite_score']:.1f} - {item['action_label']}")
            for reason in item["reasons"][:3]:
                lines.append(f"  - {reason}")
        return "\n".join(lines)

    def _html(self, summary: dict) -> str:
        rows = "\n".join(
            f"<tr><td>{item['symbol']}</td><td>{item['composite_score']:.1f}</td>"
            f"<td>{item['action_label']}</td><td>{'; '.join(item['reasons'][:3])}</td></tr>"
            for item in summary["top_opportunities"]
        )
        return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><title>stock_engine Report</title></head>
<body>
<h1>stock_engine {summary['report_type'].title()} Report</h1>
<p>Generated at {summary['generated_at']}</p>
<table border="1" cellpadding="6" cellspacing="0">
<thead><tr><th>Symbol</th><th>Composite</th><th>Action</th><th>Reasons</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</body>
</html>"""
