# Copyright (C) 2026 Sushil Walunj and Rishab Iyer
#
#This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np
import openpyxl as oe

# Expenditures that differ by no more than this fraction of the budget are treated as equal.
DEFAULT_TOLERANCE = 1e-9
# At most this many problems are listed when a data file is rejected.
MAX_REPORTED_PROBLEMS = 10

def find_data_problems(p: np.ndarray, q: np.ndarray) -> List[str]:
    """Returns a description of every inadmissible entry in p and q."""
    problems = []
    for name, matrix in (("price", p), ("quantity", q)):
        for t, g in np.argwhere(~np.isfinite(matrix)):
            problems.append(f"observation {t+1}, good {g+1}: {name} is not a finite number")
    for t, g in np.argwhere(p <= 0):
        problems.append(f"observation {t+1}, good {g+1}: price must be greater than zero")
    for t, g in np.argwhere(q < 0):
        problems.append(f"observation {t+1}, good {g+1}: quantity must not be negative")
    for t in np.flatnonzero(np.all(q == 0, axis=1)):
        problems.append(f"observation {t+1}: all quantities are zero, so expenditure is zero")
    return problems

class RevealedPreferenceAnalyser:
    def __init__(self, p: np.ndarray, q: np.ndarray, tolerance: float = DEFAULT_TOLERANCE):
        """
        Initializes the analyser with price and quantity data.
        """
        if p.shape != q.shape or p.ndim != 2:
            raise ValueError("Price and quantity matrices must be 2D and have the same shape.")
        self.p = p.astype(float)
        self.q = q.astype(float)
        problems = find_data_problems(self.p, self.q)
        if problems:
            raise ValueError("; ".join(problems[:MAX_REPORTED_PROBLEMS]))
        self.tolerance = tolerance
        self.num_observations = p.shape[0]
        # Pre-compute relationships
        self._compute_relations()

    def _warshall(self, relation_matrix: np.ndarray) -> np.ndarray:
        """Computes the transitive closure using Warshall's algorithm."""
        n = relation_matrix.shape[0]
        closure = relation_matrix.copy().astype(bool)
        for k in range(n):
            # every row i that reaches k also reaches whatever k reaches
            closure |= closure[:, k:k+1] & closure[k:k+1, :]
        return closure

    def _compute_relations(self, e: float = 1.0):
        """
        Internal method to compute the fundamental revealed preference relations.
        """
        if self.num_observations < 1:
            self.DRP = self.P0 = self.RP = self.bundles_are_different = np.array([])  # type: ignore
            return
        expenditures = self.p @ self.q.T
        actual_expenditures = np.diag(expenditures) * e
        difference = actual_expenditures[:, np.newaxis] - expenditures
        # The margin is relative to the budget, so rescaling prices does not change results.
        margin = self.tolerance * np.diag(expenditures)[:, np.newaxis]
        self.DRP = (difference >= -margin).astype(bool)
        self.P0 = (difference > margin).astype(bool)
        self.RP = self._warshall(self.DRP)
        self.bundles_are_different = np.any(self.q[:, np.newaxis, :] != self.q[np.newaxis, :, :], axis=2)

    def check_warp(self) -> int:
        """
        Counts WARP violations based on the number of violating observations.
        """
        if self.num_observations < 2:
            return 0
        violation_matrix = self.DRP & self.DRP.T & self.bundles_are_different
        np.fill_diagonal(violation_matrix, False)
        violating_rows = np.any(violation_matrix, axis=1)
        return int(np.sum(violating_rows))

    def check_sarp(self) -> int:
        """Counts the number of SARP violations."""
        if self.num_observations < 2:
            return 0
        violation_matrix = (self.RP & self.DRP.T & self.bundles_are_different).astype(bool)
        np.fill_diagonal(violation_matrix, False)
        return int(np.sum(np.any(violation_matrix, axis=1)))

    def check_garp(self) -> int:
        """Counts the number of GARP violations."""
        if self.num_observations < 1:
            return 0
        violation_matrix = (self.RP & self.P0.T).astype(bool)
        return int(np.sum(np.any(violation_matrix, axis=1)))

    def calculate_ccei(self) -> float:
        """Computes Afriat's Critical Cost Efficiency Index (CCEI)."""
        if self.check_garp() == 0:
            return 1.0
        lower_bound, upper_bound = 0.0, 1.0
        for _ in range(100):
            e = (lower_bound + upper_bound) / 2.0
            if e == lower_bound or e == upper_bound: 
                break
            temp_analyser = RevealedPreferenceAnalyser(self.p, self.q, self.tolerance)
            temp_analyser._compute_relations(e=e)
            if temp_analyser.check_garp() == 0:
                lower_bound = e
            else:
                upper_bound = e
        return float(lower_bound)
    
    def run_all_checks(self) -> Dict:
        """Runs all checks and returns a dictionary of results."""
        return {
            "WARP_Violations": self.check_warp(),
            "SARP_Violations": self.check_sarp(),
            "GARP_Violations": self.check_garp(),
            "CCEI_Score": self.calculate_ccei(),
        }
#For Shape Align
def align_shapes(p: np.ndarray, q: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Ensure p and q have identical shape by trying sensible transposes.
    """
    p = np.array(p, dtype=float)
    q = np.array(q, dtype=float)
    if p.shape == q.shape: return p, q
    if p.shape == q.T.shape: return p, q.T
    if p.T.shape == q.shape: return p.T, q
    if p.T.shape == q.T.shape: return p.T, q.T
    raise ValueError(f"Incompatible shapes: p{p.shape} vs q{q.shape}. Please transpose one of the matrices.")
#For CSV Reading and conv. 
def read_rows(filepath: Path) -> List[Tuple[int, List[str]]]:
    """Reads a CSV file as (line number, cells) pairs, keeping blank rows."""
    # utf-8-sig removes the byte order mark that Excel adds to "CSV UTF-8" files.
    with filepath.open('r', newline='', encoding='utf-8-sig') as csvfile:
        reader = csv.reader(csvfile)
        return [(reader.line_num, [cell.strip() for cell in row]) for row in reader]

def is_long_format(filepath: Path) -> bool:
    """A long format file starts with a header row that names a subject_id column."""
    try:
        for _, row in read_rows(filepath):
            if any(row):
                return "subject_id" in [cell.lower() for cell in row]
    except (OSError, UnicodeDecodeError, csv.Error):
        pass  # the block parser reports the problem
    return False

def to_number(cell: str, where: str, problems: List[str]) -> float:
    """Converts one cell to a number, recording why it cannot be used."""
    if cell == "":
        problems.append(f"{where}: missing value")
    else:
        try:
            value = float(cell)
            if np.isfinite(value):
                return value
            problems.append(f"{where}: '{cell}' is not a finite number")
        except ValueError:
            problems.append(f"{where}: '{cell}' is not a number")
    return float("nan")

def raise_if_problems(problems: List[str]) -> None:
    if not problems: return
    shown = problems[:MAX_REPORTED_PROBLEMS]
    if len(problems) > len(shown):
        shown.append(f"... and {len(problems) - len(shown)} more")
    raise ValueError("\n   " + "\n   ".join(shown))

def parse_and_detect_dimensions(filepath: Path,num_observations_per_subject: int ) -> Tuple[Dict[int, np.ndarray], int, int, int]:
    """Parses a CSV file, automatically detecting the number of subjects and goods."""
    try:
        # Rows that are empty or contain only commas separate groups of rows.
        groups: List[list] = [[]]
        for line_number, row in read_rows(filepath):
            if any(row): groups[-1].append((line_number, row))
            elif groups[-1]: groups.append([])
        groups = [group for group in groups if group]
        all_rows = [item for group in groups for item in group]
        if not all_rows: raise ValueError("CSV file is empty or contains only empty rows.")
        total_data_rows, num_goods = len(all_rows), len(all_rows[0][1])

        problems: List[str] = []
        values = np.full((total_data_rows, num_goods), np.nan)
        for index, (line_number, row) in enumerate(all_rows):
            where = f"line {line_number} (subject block {index // num_observations_per_subject + 1})"
            if len(row) != num_goods:
                problems.append(f"{where}: expected {num_goods} values, found {len(row)}")
                continue
            for g, cell in enumerate(row):
                values[index, g] = to_number(cell, f"{where}, column {g+1}", problems)
            if np.any(values[index] < 0):
                problems.append(f"{where}: quantity must not be negative")
            elif np.all(values[index] == 0):
                problems.append(f"{where}: all quantities are zero, so expenditure is zero")
        raise_if_problems(problems)

        for group in groups:
            if len(group) % num_observations_per_subject != 0:
                raise ValueError(
                    f"The block of rows starting on line {group[0][0]} has {len(group)} rows, "
                    f"which is not a multiple of {num_observations_per_subject}. "
                    "Check for missing or repeated rows."
                )
        num_subjects = total_data_rows // num_observations_per_subject
        print(f"File read successfully. Detected {num_subjects} subjects and {num_goods} goods.")
        subjects_data: Dict[int, np.ndarray] = {}
        for i in range(num_subjects):
            start_idx = i * num_observations_per_subject
            subjects_data[i + 1] = values[start_idx:start_idx + num_observations_per_subject]
        return subjects_data, num_observations_per_subject, num_goods, num_subjects
    except FileNotFoundError:
        print(f"Error: File '{filepath}' not found.")
        return {}, 0, 0, 0
    except (OSError, ValueError, csv.Error) as e:
        print(f"Error processing CSV: {e}")
        return {}, 0, 0, 0

def parse_long_format(filepath: Path) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """
    Parses a CSV file with the header subject_id, observation, q1..qn, p1..pn.
    Each subject may have its own prices and its own number of observations,
    and rows may appear in any order. Returns {subject_id: (prices, quantities)}.
    """
    try:
        rows = [(n, row) for n, row in read_rows(filepath) if any(row)]
        header = [cell.lower() for cell in rows[0][1]]
        num_goods = sum(1 for name in header if re.fullmatch(r"q\d+", name))
        expected = (["subject_id", "observation"]
                    + [f"q{g}" for g in range(1, num_goods + 1)]
                    + [f"p{g}" for g in range(1, num_goods + 1)])
        if num_goods == 0 or sorted(header) != sorted(expected):
            raise ValueError("The header must be subject_id, observation, q1..qn, p1..pn "
                             "with the same number of q and p columns.")
        if len(rows) == 1: raise ValueError("The file has a header but no data rows.")
        column = {name: i for i, name in enumerate(header)}

        problems: List[str] = []
        records: Dict[str, Dict[int, tuple]] = {}
        for line_number, row in rows[1:]:
            where = f"line {line_number}"
            if len(row) != len(header):
                problems.append(f"{where}: expected {len(header)} values, found {len(row)}")
                continue
            subject, observation = row[column["subject_id"]], row[column["observation"]]
            if not subject:
                problems.append(f"{where}: subject_id is missing"); continue
            number = to_number(observation, f"{where}, observation", problems)
            if not np.isfinite(number): continue
            if number < 1 or number != int(number):
                problems.append(f"{where}: observation must be a positive whole number"); continue
            q_row = [to_number(row[column[f"q{g}"]], f"{where}, q{g}", problems) for g in range(1, num_goods + 1)]
            p_row = [to_number(row[column[f"p{g}"]], f"{where}, p{g}", problems) for g in range(1, num_goods + 1)]
            if any(value <= 0 for value in p_row):
                problems.append(f"{where}: price must be greater than zero")
            if any(value < 0 for value in q_row):
                problems.append(f"{where}: quantity must not be negative")
            elif all(value == 0 for value in q_row):
                problems.append(f"{where}: all quantities are zero, so expenditure is zero")
            seen = records.setdefault(subject, {})
            if int(number) in seen:
                problems.append(f"{where}: subject {subject}, observation {int(number)} "
                                f"already appears on line {seen[int(number)][0]}")
                continue
            seen[int(number)] = (line_number, p_row, q_row)
        raise_if_problems(problems)

        subjects: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        for subject, observations in records.items():
            order = sorted(observations)
            subjects[subject] = (np.array([observations[t][1] for t in order]),
                                 np.array([observations[t][2] for t in order]))
        counts = [len(observations) for observations in records.values()]
        print(f"File read successfully. Detected {len(subjects)} subjects and {num_goods} goods, "
              f"with {min(counts)} to {max(counts)} observations per subject.")
        gaps = [subject for subject, obs in records.items() if sorted(obs) != list(range(1, len(obs) + 1))]
        if gaps:
            print(f"Warning: observation numbers are not 1, 2, 3, ... for {len(gaps)} subject(s), "
                  f"for example '{gaps[0]}'. Check for missing records.")
        return subjects
    except FileNotFoundError:
        print(f"Error: File '{filepath}' not found.")
    except (OSError, ValueError, IndexError, csv.Error) as e:
        print(f"Error processing CSV: {e}")
    return {}

def save_results_to_excel(results: List[Dict], output_path: Path):
    """Saves analysis results to a styled Excel file."""
    if not results: print("No results to save."); return
    wb = oe.Workbook()
    ws = wb.active
    ws.title = "Revealed Preference Results"
    headers = list(results[0].keys())
    ws.append(headers)
    for cell in ws[1]: cell.font = oe.styles.Font(bold=True)
    for res in results: ws.append(list(res.values()))
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, str): cell.data_type = "s"  # never treat an ID as a formula
    for col in ws.columns:
        max_length = 0
        for cell in col:
            try: max_length = max(max_length, len(str(cell.value)))
            except: pass
        ws.column_dimensions[col[0].column_letter].width = (max_length + 2)
    try:
        wb.save(output_path)
        print(f"\nResults successfully saved to '{output_path}'")
    except Exception as e:
        print(f"\nError saving Excel file: {e}")

def get_positive_integer(prompt: str) -> int:
    """Loops until the user enters a positive integer."""
    while True:
        try:
            value = int(input(prompt))
            if value > 0: return value
            print("Please enter a positive number.")
        except ValueError:
            print("Invalid input. Please enter an integer.")

def get_matrix_from_user(rows: int, cols: int, name: str, positive: bool = False) -> np.ndarray:
    """Prompts the user to enter a matrix of given dimensions (rows x cols)."""
    matrix = []
    print(f"\n--- Enter {name} Data ({rows} rows x {cols} columns) ---")
    for i in range(rows):
        while True:
            prompt = f"   Enter {name} for row {i+1} (space-separated {cols} values): "
            try:
                row = [float(x) for x in input(prompt).split()]
                if len(row) != cols: print(f"Expected {cols} values but got {len(row)}."); continue
                if not all(np.isfinite(row)): print("Values must be finite numbers."); continue
                if positive and min(row) <= 0: print("Prices must be greater than zero."); continue
                if min(row) < 0: print("Values must not be negative."); continue
                matrix.append(row); break
            except ValueError: print("Invalid input. Please enter numbers only.")
    return np.array(matrix, dtype=float)

def get_filepath(prompt: str, extension: str, must_exist: bool) -> Path:
    """Prompts for a filepath, validates it, and returns a Path object."""
    while True:
        path_str = input(prompt).strip().strip("\"'")
        if not path_str: print("File path cannot be empty."); continue
        path = Path(path_str).with_suffix(extension)
        if must_exist and not path.exists():
            print(f"Error: File not found at '{path}'.")
        else:
            return path
def run_single_subject_ui():
    """UI flow for analyzing a single subject's data."""
    print("\n--- Single Subject Analysis ---")
    num_obs = get_positive_integer("Enter the number of observations (rows): ")
    num_goods = get_positive_integer("Enter the number of goods (columns): ")
    p = get_matrix_from_user(num_obs, num_goods, "prices", positive=True)
    q = get_matrix_from_user(num_obs, num_goods, "quantities")
    try:
        p_aligned, q_aligned = align_shapes(p, q)
    except ValueError as e:
        print(f"Shape alignment error: {e}"); return

    try:
        analyser = RevealedPreferenceAnalyser(p_aligned, q_aligned)
    except ValueError as e:
        print(f"Data error: {e}"); return
    results = analyser.run_all_checks()
    print("\n--- Analysis Results ---")
    print(f"   - WARP Violations: {results['WARP_Violations']}")
    print(f"   - SARP Violations: {results['SARP_Violations']}")
    print(f"   - GARP Violations: {results['GARP_Violations']}")
    print(f"   - CCEI Score: {results['CCEI_Score']:.4f}")

def run_multi_subject_ui():
    """UI flow for analyzing multiple subjects with auto-detection."""
    print("\n--- Multiple Subject Analysis from CSV ---")
    csv_path = get_filepath("Enter source CSV file path for quantities: ", ".csv", must_exist=True)
    long_format = is_long_format(csv_path)
    # subject_id -> (price matrix, quantity matrix)
    subjects: Dict = {}
    if long_format:
        subjects = parse_long_format(csv_path)
    else:
        num_obs_per_subject = get_positive_integer("Enter the number of observations (rows) per subject: ")
        subjects_q_data, num_obs, num_goods, _ = parse_and_detect_dimensions(csv_path, num_obs_per_subject)
        if subjects_q_data:
            print("\n--- Enter price matrix P (same for all subjects) ---")
            p_input = get_matrix_from_user(num_obs, num_goods, "prices (P)", positive=True)
            subjects = {sid: align_shapes(p_input, q_matrix) for sid, q_matrix in subjects_q_data.items()}
    if not subjects: print("\nAnalysis aborted due to CSV parsing errors."); return
    excel_path = get_filepath("Enter target Excel file name to save results: ", ".xlsx", must_exist=False)
    all_results = []
    print("\nAnalyzing data...")
    header = f"{'Subject':<10} | {'WARP':<7} | {'SARP':<7} | {'GARP':<7} | {'CCEI':<7}"
    print(header)
    print("-" * len(header))

    for subject_id, (p_matrix, q_matrix) in subjects.items():
        res = RevealedPreferenceAnalyser(p_matrix, q_matrix).run_all_checks()

        print(f"{subject_id:<10} | {res['WARP_Violations']:<7} | {res['SARP_Violations']:<7} | {res['GARP_Violations']:<7} | {res['CCEI_Score']:<7.4f}")

        record = {'Subject_ID': subject_id}
        if long_format: record['Observations'] = len(q_matrix)
        record.update(res)
        all_results.append(record)
    save_results_to_excel(all_results, excel_path)

def main_menu():
    """Displays the main menu and directs user to the chosen analysis."""
    print("=" * 60)
    print("\tRevealed Preference Analysis Tool to count the number of WARP, SARP, and GARP violations, and calculates CCEI for the same")
    print("=" * 60)
    while True:
        print("\n--- Main Menu ---")
        print("   1. Analyze a Single Subject (Manual Input)")
        print("   2. Analyze Multiple Subjects (from CSV)")
        print("   0. Exit")
        choice = input("Enter your choice (1, 2, or 0): ")
        if choice == '1': run_single_subject_ui()
        elif choice == '2': run_multi_subject_ui()
        elif choice == '0': 
            print("\nExiting program.")
            quit()
        else: print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main_menu()
