"""Load the public GitHub contribution calendar and derive the numbers the artwork shows."""
import json
import os
import re
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta

LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
QUERY = '''query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  weeks { contributionDays { date contributionCount contributionLevel } } } } } }'''


@dataclass
class Day:
    date: date
    count: int
    level: int


def fetch(login):
    """GraphQL when a token exists (GitHub Actions), the public profile page otherwise."""
    token = os.environ.get('GH_TOKEN')
    if token:
        body = json.dumps({'query': QUERY, 'variables': {'login': login}}).encode()
        request = urllib.request.Request('https://api.github.com/graphql', data=body, headers={
            'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
        if payload.get('errors'):
            raise RuntimeError(payload['errors'])
        weeks = payload['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
        days = [Day(date.fromisoformat(d['date']), d['contributionCount'], LEVELS[d['contributionLevel']])
                for w in weeks for d in w['contributionDays']]
    else:
        with urllib.request.urlopen(f'https://github.com/users/{login}/contributions', timeout=30) as response:
            page = response.read().decode()
        counts = {}
        for cell, label in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)<', page):
            number = re.match(r'([\d,]+) contribution', label.strip())
            counts[cell] = int(number[1].replace(',', '')) if number else 0
        days = []
        for tag in re.findall(r'<td[^>]*data-date=[^>]*>', page):
            attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
            days.append(Day(date.fromisoformat(attr['data-date']), counts[attr['id']], int(attr['data-level'])))
    if not days:
        raise RuntimeError('the contribution calendar came back empty')
    return sorted(days, key=lambda d: d.date)


class Activity:
    def __init__(self, days):
        self.days = days
        self.total = sum(d.count for d in days)
        self.active = [d for d in days if d.count]
        self.best = max(days, key=lambda d: d.count)
        self.average = self.total / len(self.active) if self.active else 0
        self.first = self.active[0].date if self.active else days[-1].date
        self.since = [d for d in days if d.date >= self.first]
        self.longest = run = 0
        for d in days:
            run = run + 1 if d.count else 0
            self.longest = max(self.longest, run)
        # A day that has just started does not break the streak.
        tail = days[:-1] if not days[-1].count else days
        self.streak = 0
        for d in reversed(tail):
            if not d.count:
                break
            self.streak += 1
        self.weekday = [0] * 7  # Monday first
        for d in days:
            self.weekday[d.date.weekday()] += d.count

    def weeks(self, limit=None):
        """Sunday-first weeks as lists of (row, Day). With a limit, start where activity started."""
        days = self.days
        if limit:
            sunday = lambda d: d - timedelta(days=(d.weekday() + 1) % 7)
            start = max(sunday(self.first), sunday(days[-1].date) - timedelta(weeks=limit - 1))
            days = [d for d in days if d.date >= start]
        out = []
        for d in days:
            row = (d.date.weekday() + 1) % 7
            if row == 0 or not out:
                out.append([])
            out[-1].append((row, d))
        return out
