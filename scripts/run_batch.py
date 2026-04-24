#!/usr/bin/env python3
"""
CLI batch runner for GenesisKB evaluation pipeline.

Usage:
    python scripts/run_batch.py --input urls.txt --output results.csv

Input file format (urls.txt):
    # Lines starting with # are ignored
    https://www.youtube.com/watch?v=...
    https://www.youtube.com/watch?v=...   conference="Bitcoin 2025" year=2025 lang=en

Displays live rich progress table. Writes CSV on completion.
"""

import asyncio
import os
import re
import sys
from pathlib import Path

# Allow imports from repo root
sys.path.insert(0, str(Path(__file__).parent.parent))
# Allow imports from transcription_engine
sys.path.insert(
    0,
    str(Path(__file__).parent.parent / "transcription_engine"),
)

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.live import Live
from rich.table import Table

from storage.database import init_db
from storage.csv_exporter import export_to_csv_file
from storage.database import get_session

load_dotenv()
console = Console()


def _parse_url_line(line: str) -> dict:
    """Parse a URL line with optional key=value metadata."""
    line = line.strip()
    if not line or line.startswith("#"):
        return {}
    parts = line.split()
    url = parts[0]
    meta = {"url": url, "conference": "", "year": 0, "language": "en"}
    for part in parts[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            k = k.strip().strip('"')
            v = v.strip().strip('"')
            if k in ("conference",):
                meta["conference"] = v
            elif k in ("year",):
                try:
                    meta["year"] = int(v)
                except ValueError:
                    pass
            elif k in ("lang", "language"):
                meta["language"] = v
    return meta


def _build_table(jobs: list[dict]) -> Table:
    table = Table(
        title="GenesisKB Evaluation Batch",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("#", style="dim", width=4)
    table.add_column("Title", min_width=30)
    table.add_column("Status", width=14)
    table.add_column("Whisper WER", justify="right", width=12)
    table.add_column("Gemini WER", justify="right", width=11)
    table.add_column("Sarvam WER", justify="right", width=11)
    table.add_column("Best", width=20)

    for i, job in enumerate(jobs, 1):
        status = job.get("status", "pending")
        color = {
            "done": "green",
            "failed": "red",
            "running": "yellow",
            "pending": "white",
        }.get(status, "white")

        def fmt_wer(v):
            return f"{v:.3f}" if v is not None else "—"

        table.add_row(
            str(i),
            job.get("title", job.get("url", ""))[:45],
            f"[{color}]{status}[/{color}]",
            fmt_wer(job.get("whisper_wer")),
            fmt_wer(job.get("gemini_wer")),
            fmt_wer(job.get("sarvam_wer")),
            job.get("best_provider", "—"),
        )
    return table


async def _process_one(job: dict, live: Live, jobs: list[dict], idx: int) -> None:
    from evaluation.runner import run_evaluation
    from storage.models import TranscriptProvider

    jobs[idx]["status"] = "running"
    jobs[idx]["title"] = job["url"]
    live.update(_build_table(jobs))

    async def progress_cb(msg: dict):
        step = msg.get("step", "")
        if step == "done":
            metrics = msg.get("metrics", {})
            def _wer(provider_key):
                m = metrics.get(provider_key)
                if isinstance(m, dict):
                    return m.get("wer")
                if hasattr(m, "wer"):
                    return m.wer
                return None

            jobs[idx]["whisper_wer"] = _wer(TranscriptProvider.openai_whisper.value)
            jobs[idx]["gemini_wer"] = _wer(TranscriptProvider.gemini_flash.value)
            jobs[idx]["sarvam_wer"] = _wer(TranscriptProvider.sarvam_saaras.value)
            jobs[idx]["best_provider"] = msg.get("best_provider", "openai-whisper")
            jobs[idx]["title"] = msg.get("title", job["url"])
        live.update(_build_table(jobs))

    try:
        result = await run_evaluation(
            youtube_url=job["url"],
            conference=job.get("conference", ""),
            year=job.get("year", 0),
            language=job.get("language", "en"),
            progress_cb=progress_cb,
        )
        jobs[idx]["status"] = "done"
        jobs[idx]["title"] = result.get("title", job["url"])
    except Exception as e:
        jobs[idx]["status"] = "failed"
        jobs[idx]["error"] = str(e)
        console.print(f"[red]Error processing {job['url']}: {e}[/red]")

    live.update(_build_table(jobs))


@click.command()
@click.option(
    "--input", "-i", "input_file",
    required=True,
    type=click.Path(exists=True),
    help="Text file with YouTube URLs (one per line).",
)
@click.option(
    "--output", "-o", "output_file",
    default="results.csv",
    help="Output CSV file path.",
)
def main(input_file: str, output_file: str):
    """Run full evaluation pipeline on a batch of YouTube URLs."""
    init_db()

    raw_lines = Path(input_file).read_text().splitlines()
    job_metas = [_parse_url_line(line) for line in raw_lines]
    job_metas = [m for m in job_metas if m.get("url")]

    if not job_metas:
        console.print("[red]No valid URLs found in input file.[/red]")
        sys.exit(1)

    console.print(
        f"[bold]GenesisKB Batch Evaluation[/bold] — {len(job_metas)} URLs"
    )
    console.print(
        f"[dim]Output: {output_file} | Log level: {os.getenv('LOG_LEVEL', 'INFO')}[/dim]\n"
    )

    jobs = [{"url": m["url"], "status": "pending"} for m in job_metas]

    async def run_all():
        with Live(_build_table(jobs), console=console, refresh_per_second=4) as live:
            for i, meta in enumerate(job_metas):
                await _process_one(meta, live, jobs, i)

    asyncio.run(run_all())

    # Export CSV
    console.print(f"\n[bold green]All done! Exporting CSV to {output_file}...[/bold green]")
    with get_session() as session:
        export_to_csv_file(session, output_file)

    done = sum(1 for j in jobs if j["status"] == "done")
    failed = sum(1 for j in jobs if j["status"] == "failed")
    console.print(
        f"[green]{done} succeeded[/green], [red]{failed} failed[/red]. "
        f"Results saved to [bold]{output_file}[/bold]"
    )


if __name__ == "__main__":
    main()
