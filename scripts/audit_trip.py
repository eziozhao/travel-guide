#!/usr/bin/env python3
"""Audit a travel manifest without network access or third-party packages."""
import argparse
import csv
from datetime import date, timedelta
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlparse


def audit(data, root, final=False):
    errors, warnings, rows = [], [], []
    def error(message):
        errors.append(message)
    def pending(message):
        (errors if final else warnings).append(message)
    def number(value, minimum=0):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= minimum
    def http(value):
        return isinstance(value, str) and urlparse(value).scheme in ('http', 'https') and bool(urlparse(value).netloc)
    if not isinstance(data, dict):
        return {'errors': ['Manifest must be an object'], 'warnings': [], 'attractions': 0, 'rows': []}
    trip = data.get('trip', {})
    if not isinstance(trip, dict):
        trip = {}
        error('trip must be an object')
    try:
        start, end = date.fromisoformat(trip['start_date']), date.fromisoformat(trip['end_date'])
        if end < start:
            raise ValueError('end before start')
        expected = [(start + timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
    except (KeyError, ValueError, TypeError):
        expected = []
        error('Invalid start_date/end_date; use YYYY-MM-DD with end >= start')
    for key in ('travelers', 'rooms_per_night'):
        value = trip.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            error('trip.' + key + ' must be a positive integer')
    cap = trip.get('room_night_cap')
    if cap is not None and not number(cap, 0.01):
        error('room_night_cap must be positive when supplied')
        cap = None
    days = data.get('days', [])
    if not isinstance(days, list) or not all(isinstance(d, dict) for d in days):
        error('days must be an array of objects')
        days = []
    dates = [d.get('date') for d in days]
    if expected and dates != expected:
        error('days must contain every trip date exactly once, in order')
    if 'guide' in data:
        from elevation import assess
        try:
            assess(data)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
            error('海拔与附图判断错误 '+str(exc))
    room_nights, lodging = 0, 0.0
    lodging_complete = True
    for i, day in enumerate(days):
        label = str(day.get('date', 'day ' + str(i+1)))
        if not day.get('route'):
            error(label + ': missing route')
        if expected and label != expected[-1]:
            if not day.get('overnight'):
                error(label + ': missing overnight location (overnight transport may be named)')
            count, rate = day.get('room_count'), day.get('room_rate_estimate')
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                error(label + ': invalid room_count')
                lodging_complete = False
            else:
                room_nights += count
                if count != trip.get('rooms_per_night') and not day.get('room_count_note'):
                    error(label + ': room_count differs; supply room_count_note explaining the exception')
                if count and not number(rate):
                    pending(label + ': missing room_rate_estimate')
                    lodging_complete = False
                elif count:
                    lodging += count * rate
                    if cap is not None and rate > cap:
                        error(label + ': estimated room rate exceeds stated cap')
        elif expected and label == expected[-1] and day.get('room_count', 0) != 0:
            error(label + ': final day has lodging; extend trip dates or correct room_count')
        driving = day.get('driving_hours_range')
        if driving is not None:
            if not isinstance(driving, list) or len(driving) != 2 or not all(number(v) for v in driving) or driving[0] > driving[1]:
                error(label + ': invalid driving_hours_range')
    attractions = data.get('attractions', [])
    if not isinstance(attractions, list) or not all(isinstance(a, dict) for a in attractions):
        attractions = []
        error('attractions must be an array of objects')
    if not attractions:
        error('No attractions recorded; include main, optional, enroute and backup sights')
    seen, image_owners = set(), {}
    for item in attractions:
        name, identity = str(item.get('name', '(unnamed)')), item.get('id')
        if not isinstance(identity, str) or not identity or identity in seen:
            error(name + ': missing or duplicate attraction id')
        if isinstance(identity, str):
            seen.add(identity)
        if item.get('role') not in ('main', 'optional', 'enroute', 'backup'):
            error(name + ': invalid role')
        for key in ('summary', 'photo_spot'):
            if not item.get(key):
                pending(name + ': missing ' + key)
        assigned = item.get('day_dates', [])
        if not isinstance(assigned, list) or any(d not in dates for d in assigned):
            error(name + ': day_dates must refer to actual itinerary dates')
        if item.get('role') == 'main' and not assigned:
            error(name + ': main attraction is not assigned to a day')
        images = item.get('images', [])
        if not isinstance(images, list) or not images:
            error(name + ': missing matching attraction photo')
            rows.append([identity, name, item.get('role'), '', '', 'missing'])
            continue
        for image in images:
            if not isinstance(image, dict):
                error(name + ': image must be an object')
                continue
            asset = image.get('path') or image.get('url') or ''
            if image.get('path'):
                path = (root / image['path']).resolve()
                if not path.is_relative_to(root.resolve()):
                    error(name + ': photo path escapes asset root')
                elif not path.is_file() or path.stat().st_size == 0:
                    error(name + ': photo file missing or empty: ' + image['path'])
            elif not http(image.get('url')):
                error(name + ': photo needs an existing local path or HTTP(S) url')
            if not http(image.get('source_url')):
                error(name + ': missing original source page URL')
            for field in ('caption', 'credit', 'rights'):
                if not image.get(field):
                    pending(name + ': missing image ' + field)
            for field in ('visual_verified', 'display_verified'):
                if image.get(field) is not True:
                    pending(name + ': ' + field + ' not confirmed')
            if asset:
                if asset in image_owners and image_owners[asset] != identity and not image.get('shared_image_note'):
                    error(name + ': photo shared with another attraction without shared_image_note')
                image_owners[asset] = identity
            rows.append([identity, name, item.get('role'), asset, image.get('source_url', ''),
                         'verified' if image.get('visual_verified') is True and image.get('display_verified') is True else 'pending'])
    budget = data.get('budget', [])
    if not isinstance(budget, list) or not all(isinstance(b, dict) for b in budget):
        budget = []
        error('budget must be an array of objects')
    if not budget:
        pending('Budget has not been recorded')
    for item in budget:
        if not number(item.get('amount')):
            error(str(item.get('name', 'budget item')) + ': invalid amount')
        if item.get('status') not in ('estimate', 'quoted', 'booked'):
            error(str(item.get('name', 'budget item')) + ': invalid price status')
    valid_costs = [b['amount'] for b in budget if number(b.get('amount'))]
    total = round(sum(valid_costs), 2)
    declared = data.get('budget_total')
    if declared is not None and (not number(declared) or abs(total-declared) > 0.01):
        error('budget_total differs from sum of budget items')
    lodging_items = [b for b in budget if b.get('category') == 'lodging']
    if lodging_complete and lodging_items and all(number(b.get('amount')) for b in lodging_items):
        if abs(sum(b['amount'] for b in lodging_items)-lodging) > 0.01:
            error('Lodging budget differs from daily room_count × room_rate_estimate')
    return {'errors': errors, 'warnings': warnings, 'attractions': len(attractions),
            'days': len(days), 'room_nights': room_nights, 'estimated_lodging': round(lodging, 2),
            'budget_total': total, 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--root', type=Path, help='Asset root; defaults to manifest directory')
    parser.add_argument('--csv', type=Path, help='Write attraction photo checklist (UTF-8 BOM)')
    parser.add_argument('--final', action='store_true', help='Treat unverified photos/metadata and incomplete estimates as errors')
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
        result = audit(data, args.root or args.manifest.parent, args.final)
    except (OSError, ValueError, TypeError) as exc:
        print(json.dumps({'errors': [str(exc)]}, ensure_ascii=False), file=sys.stderr)
        return 2
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['景点ID', '地点', '行程属性', '图片路径或URL', '作品页', '核对状态'])
            writer.writerows(result['rows'])
    result.pop('rows')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
