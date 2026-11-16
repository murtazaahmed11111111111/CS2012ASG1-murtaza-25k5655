""

import csv
import json
import math                     
import os
from abc import ABC, abstractmethod
from datetime import datetime


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORT_FILE = os.path.join(BASE_DIR, "exported_transactions.csv")
AUDIT_FILE = os.path.join(BASE_DIR, "audit_log.txt")


CPY_MARKER = "cpy-333"   
CPY_ROW_ID = "CPY-0000"   

class InvalidTransactionError(Exception):
    """One transaction broke a rule (bad amount, bad date, ...)."""


class FileLoadError(Exception):
    """A whole file could not be read."""


class ExportError(Exception):
    """Export could not be completed."""




class Transaction(ABC):
    TYPE_NAME = "Unknown"

    def __init__(self, city, date, time, amount, status):
       
        self.city = city
        self.date = date
        self.time = time
        self.amount = amount
        self.status = status

    @property
    def city(self):
        return self._city

    @city.setter
    def city(self, value):
        if type(value) != str or value.strip() == "":
            raise InvalidTransactionError("City must be text")
        self._city = value.strip()

    @property
    def date(self):
        return self._date

    @date.setter
    def date(self, value):
    
        if type(value) != str:
            raise InvalidTransactionError("Date must be text")
        try:
            parsed = datetime.strptime(value.strip(), "%Y-%m-%d")
            self._date = parsed.strftime("%Y-%m-%d")
        except ValueError:
            raise InvalidTransactionError("Bad date format")

    @property
    def time(self):
        return self._time

    @time.setter
    def time(self, value):
        if type(value) != str:   
            raise InvalidTransactionError("Time must be text")
        try:
            parsed = datetime.strptime(value.strip(), "%H:%M:%S")
            self._time = parsed.strftime("%H:%M:%S")
        except ValueError:
            try:
                parsed = datetime.strptime(value.strip(), "%H:%M")
                self._time = parsed.strftime("%H:%M:%S")
            except ValueError:
                raise InvalidTransactionError("Bad time format")

    @property
    def amount(self):
        return self._amount

    @amount.setter
    def amount(self, value):
        cleaned = str(value).replace("$", "").replace("Rs", "").replace(",", "").strip()
        try:
            number = float(cleaned)
        except ValueError:
            raise InvalidTransactionError("Amount must be a number")

        if not math.isfinite(number) or number <= 0:
            raise InvalidTransactionError("Amount has to be more than zero")
        self._amount = number

    @property
    def status(self):
        return self._status

    @status.setter
    def status(self, value):
        if type(value) != str or value.strip() == "":
            raise InvalidTransactionError("Status must be text")
        self._status = value.strip()

    @property
    def type_name(self):
        return self.TYPE_NAME

    @abstractmethod
    def get_net_impact(self):
        pass

    def to_row(self):
        return [self.city, self.date, self.time, self.type_name,
                f"{self.amount:.2f}", self.status]


class CreditTransaction(Transaction):
    TYPE_NAME = "Credit"

    def __init__(self, city, date, time, amount, status):
        super().__init__(city, date, time, amount, status)

    def get_net_impact(self):
        res = +self.amount
        if res <= 0:  
            raise InvalidTransactionError("Credit impact must be positive")
        return res


class DebitTransaction(Transaction):
    TYPE_NAME = "Debit"

    def __init__(self, city, date, time, amount, status):
        super().__init__(city, date, time, amount, status)

    def get_net_impact(self):
        res = -self.amount
        if res >= 0: 
            raise InvalidTransactionError("Debit impact must be negative")
        return res

class FileLoader(ABC):
    def __init__(self):
        self.skipped_rows = 0

    @abstractmethod
    def parse_file(self, filepath):
        pass

    @abstractmethod
    def read_raw_rows(self, filepath):
        pass

    def normalise_row(self, raw):
        if type(raw) != dict or None in raw:
            raise InvalidTransactionError("Row is not in the expected format")
        return {str(k).strip().lower(): v for k, v in raw.items()}

    def is_marker_row(self, row):
        return str(row.get("city", "")).strip().upper() == CPY_ROW_ID

    def create_transaction(self, row):
        t_type = str(row.get("type", "")).strip().lower()
        args = (row.get("city"), row.get("date"), row.get("time"),
                row.get("amount"), row.get("status"))
        if t_type == "credit":
            return CreditTransaction(*args)
        elif t_type == "debit":
            return DebitTransaction(*args)
        else:
            raise InvalidTransactionError("Invalid type")

    def process_rows(self, rows):
        txs = []
        for r in rows:
            try:
                txs.append(self.create_transaction(r))

            except (InvalidTransactionError, TypeError, ValueError):
                self.skipped_rows += 1
        return txs


class CSVLoader(FileLoader):
    def read_raw_rows(self, filepath):
        self.skipped_rows = 0
        rows = []
        try:
            with open(filepath, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for raw in reader:
                    try:
                        row = self.normalise_row(raw)
                        if self.is_marker_row(row):   
                            continue
                        rows.append(row)
                    except InvalidTransactionError:
                        self.skipped_rows += 1
        except (OSError, UnicodeDecodeError, csv.Error) as e:
            raise FileLoadError(str(e))
        return rows

    def parse_file(self, filepath):
        return self.process_rows(self.read_raw_rows(filepath))


class JSONLoader(FileLoader):
    def read_raw_rows(self, filepath):
        self.skipped_rows = 0
        rows = []
        try:
            with open(filepath, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            raise FileLoadError(str(e))

        if type(data) == dict:
            data = data.get("transactions", [])
        if type(data) != list:
            raise FileLoadError("JSON must contain a list of transactions")

        for item in data:
            try:
                row = self.normalise_row(item)
                if self.is_marker_row(row):
                    continue
                rows.append(row)
            except InvalidTransactionError:
                self.skipped_rows += 1
        return rows

    def parse_file(self, filepath):
        return self.process_rows(self.read_raw_rows(filepath))


def get_loader(filepath):
   
    path = filepath.lower()
    if path.endswith(".csv"):
        return CSVLoader()
    elif path.endswith(".json"):
        return JSONLoader()
    raise FileLoadError("Only .csv or .json allowed")



class IngestionQueue:

    def __init__(self):
        self.items = []

    def enqueue(self, item):
        self.items.append(item)

    def dequeue(self):
        return self.items.pop(0)   

    def is_empty(self):
        return len(self.items) == 0


class FilterHistoryStack:

    def __init__(self):
        self.items = []

    def push(self, state):
        self.items.append(state)

    def pop(self):
        return self.items.pop()  

    def is_empty(self):
        return len(self.items) == 0


class AuditNode:
    def __init__(self, record):
        if type(record) != tuple or len(record) != 4:
            raise ValueError("Audit record must be a tuple of 4 items")
        self.record = record
        self.next = None


class ExportAuditLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.count = 0  

    def append(self, record):
        node = AuditNode(record)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.count += 1
    def write_log(self, filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("FinPay Audit Log\n")
            f.write("Timestamp | Action | Records | Net Amount\n")

            curr = self.head
            while curr is not None:        
                t, a, r, n = curr.record
                f.write(f"{t} | {a} | {r} | {n:,.2f}\n")
                curr = curr.next

            f.write(CPY_MARKER + "\n")      



class FinPayEngine:
    ALL = "All"
    DEFAULT_FILTER = (ALL, ALL, ALL, ALL)  

    def __init__(self):
        self.queue = IngestionQueue()
        self.transactions = []
        self.filtered = []

        self.unique_cities = set()
        self.unique_dates = set()
        self.unique_times = set()

        self.history = FilterHistoryStack()
        self.audit_log = ExportAuditLinkedList()
        self.current_filter = self.DEFAULT_FILTER
        self.skipped = 0

    def load_file(self, filepath):
        loader = get_loader(filepath)
        raw = loader.read_raw_rows(filepath)

        for r in raw:
            self.queue.enqueue(r)

        valid = []
        skip_count = loader.skipped_rows

        while not self.queue.is_empty():
            r = self.queue.dequeue()
            try:
                valid.append(loader.create_transaction(r))
            except (InvalidTransactionError, TypeError, ValueError):  
                skip_count += 1

        self.transactions = valid
        self.skipped = skip_count

        self.unique_cities.clear()
        self.unique_dates.clear()
        self.unique_times.clear()
        for t in self.transactions:
            self.unique_cities.add(t.city)
            self.unique_dates.add(t.date)
            self.unique_times.add(t.time[:2] + ":00")

        self.history = FilterHistoryStack()
        self.current_filter = self.DEFAULT_FILTER
        self.update_filtered()
        self.log_action("LOAD")
        return len(valid), skip_count
    def get_city_options(self):
        return [self.ALL] + sorted(self.unique_cities)

    def get_date_options(self):
        return [self.ALL] + sorted(self.unique_dates)

    def get_time_options(self):
        return [self.ALL] + sorted(self.unique_times)

    def get_type_options(self):
        return [self.ALL, "Credit", "Debit"]

    def apply_filters(self, city, date, hour, t_type):
        self.history.push(self.current_filter)    
        self.current_filter = (city, date, hour, t_type)
        self.update_filtered()
        self.log_action("FILTER")

    def revert_last_filter(self):                   
        if self.history.is_empty():
            return None
        self.current_filter = self.history.pop()
        self.update_filtered()
        self.log_action("REVERT")
        return self.current_filter

    def clear_filters(self):
        if self.current_filter != self.DEFAULT_FILTER:
            self.history.push(self.current_filter)
            self.current_filter = self.DEFAULT_FILTER
            self.update_filtered()
            self.log_action("CLEAR")

    def update_filtered(self):
        c, d, h, t = self.current_filter
        res = []
        for tx in self.transactions:
            if c != self.ALL and tx.city != c:
                continue
            if d != self.ALL and tx.date != d:
                continue
            if h != self.ALL and tx.time[:2] != h[:2]:
                continue
            if t != self.ALL and tx.type_name != t:
                continue
            res.append(tx)

        if len(res) > len(self.transactions):       
            raise InvalidTransactionError("Filter logic error")
        self.filtered = res

    def filtered_net_amount(self):                  
        total = 0.0
        for tx in self.filtered:
            total += tx.get_net_impact()            
        return total

    def export(self, export_path=EXPORT_FILE, audit_path=AUDIT_FILE):
        if len(self.filtered) == 0:
            raise ExportError("Nothing to export")

        self.log_action("EXPORT")

        try:
            with open(export_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["City", "Date", "Time", "Type", "Amount", "Status"])
                for tx in self.filtered:
                    writer.writerow(tx.to_row())
                writer.writerow([CPY_ROW_ID, "", "", "", "", CPY_MARKER])
            self.audit_log.write_log(audit_path)
        except OSError as e:                     
            raise ExportError(str(e))
        return export_path, audit_path           
    def log_action(self, action):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        record = (ts, action, len(self.filtered), self.filtered_net_amount())
        self.audit_log.append(record)
