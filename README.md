# RevPref
A Python implementation of non-parametric revealed preference test (GARP) and Afriat's Critical Cost Efficiency Index (CCEI) for consumer choice data.

The program (`revpref_tool.py`) counts violations of WARP, SARP and GARP, computes the CCEI and saves one row of results per subject to an Excel file. You type answers to its questions; you do not write any code.

- [1. Install Python](#1-install-python)
- [2. Get the program](#2-get-the-program)
- [3. Set up the libraries](#3-set-up-the-libraries)
- [4. First run with the sample files](#4-first-run-with-the-sample-files)
- [5. Prepare your own data](#5-prepare-your-own-data)
- [6. Read the results](#6-read-the-results)
- [7. Error messages and common problems](#7-error-messages-and-common-problems)
- [8. Limitations](#8-limitations)

## 1. Install Python

Install **Python 3.13**. The tool was tested with Python 3.13.14, NumPy 2.5.5 and openpyxl 3.1.5; the last two are installed for you in step 3. On the download page, pick a 3.13 release rather than the newest one.

- **Windows:** download the installer from [python.org/downloads](https://www.python.org/downloads/). On the first screen tick **Add python.exe to PATH**, then choose **Install Now**.
- **macOS:** download the installer from the same page and run it.
- **Linux:** Python is usually installed already. On Ubuntu or Debian: `sudo apt install python3 python3-venv python3-pip`.

Open a terminal (**PowerShell** on Windows, **Terminal** on macOS and Linux) and check the installation:

```
python --version
```

On macOS and Linux type `python3` wherever this guide says `python`.

## 2. Get the program

On the GitHub page choose **Code → Download ZIP** and unzip it. Users of Git can instead run:

```
git clone https://github.com/sushilwalunj/RevPref.git
```

Then move the terminal into the program folder, the one that contains `revpref_tool.py`. Use the real location on your computer:

```
cd C:\Users\yourname\Downloads\RevPref-main
```

## 3. Set up the libraries

The program uses two libraries, NumPy and openpyxl. A *virtual environment* keeps them in a private folder (`.venv`) so that they do not affect other software. Create it once.

**Windows (PowerShell)**

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS and Linux**

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Check that both libraries load (use `.venv/bin/python` on macOS and Linux):

```
.venv\Scripts\python -c "import numpy, openpyxl; print('ready')"
```

## 4. First run with the sample files

Start the program:

```
.venv\Scripts\python revpref_tool.py
```

On macOS and Linux: `.venv/bin/python revpref_tool.py`. A menu appears:

```
1. Analyze a Single Subject (Manual Input)
2. Analyze Multiple Subjects (from CSV)
0. Exit
```

### Example A: one file with prices and quantities (no typing of prices)

| The program asks | You type |
|---|---|
| Enter your choice | `2` |
| Enter source CSV file path for quantities | `Trial Files/Long_format_example` |
| Enter target Excel file name to save results | `long_results` |

Expected output:

```
File read successfully. Detected 3 subjects and 3 goods, with 5 to 8 observations per subject.

Subject    | WARP    | SARP    | GARP    | CCEI
--------------------------------------------------
S01        | 0       | 0       | 0       | 1.0000
S02        | 2       | 2       | 2       | 0.9772
S03        | 2       | 2       | 2       | 0.9078
```

### Example B: quantities only, with common prices

| The program asks | You type |
|---|---|
| Enter your choice | `2` |
| Enter source CSV file path for quantities | `Trial Files/Six_subjects_8x3` |
| Enter the number of observations (rows) per subject | `8` |
| Enter prices (P) for row 1 to row 8 | the eight lines of `Trial Files/Six_subjects_8x3_prices.txt`, one at a time |
| Enter target Excel file name to save results | `six_results` |

Expected CCEI values for subjects 1 to 6: 1.0000, 1.0000, 0.9306, 0.9870, 0.9260, 0.7059.

`Trial Files/Book1.csv` is a larger test file (1920 subjects, 10 observations, 3 goods). Its prices are in `Trial Files/Example P matrix for multidata csv`. All its subject blocks are identical, so every row of the result is the same.

Type `0` to leave the program. The Excel file is saved in the folder you started the program from.

## 5. Prepare your own data

Save the file as CSV (in Excel: **File → Save As → CSV**). Use a dot as the decimal separator. Prices must be greater than zero, quantities must be zero or more, and each observation must have at least one positive quantity.

### Format 1: all subjects face the same prices

Quantities only, no header. One row per observation, one column per good. Put each subject's rows together, in the same order as the price rows. A blank row between subjects is optional but recommended, because the program can then detect a block with missing or extra rows.

```
1.81,0.19,10.51
17.28,2.26,4.13
,,
1.50,0.40,9.80
16.90,2.40,4.00
```

Every subject needs the same number of rows. Subjects are numbered 1, 2, 3 in file order.

### Format 2: different prices or unequal numbers of observations

One header row, then one row per observation. The columns are `subject_id`, `observation`, the quantities `q1, q2, ...` and the prices `p1, p2, ...`.

```
subject_id,observation,q1,q2,p1,p2
A,1,1,3,1,2
A,2,3,1,2,1
B,1,4,1,1,2
B,2,1,4,2,1
B,3,2,2,1,1
```

Rows may be in any order. Each pair of `subject_id` and `observation` must be unique. The program recognises this format by the `subject_id` header and then does not ask for prices.

## 6. Read the results

| Column | Meaning |
|---|---|
| `Subject_ID` | block number (format 1) or your `subject_id` (format 2) |
| `Observations` | number of observations (format 2 only) |
| `WARP_Violations`, `SARP_Violations`, `GARP_Violations` | number of **observations** involved in a violation |
| `CCEI_Score` | between 0 and 1; 1 means no GARP violation |

The counts are numbers of observations, not of pairs or cycles. Example with three observations: prices (1,3), (3,1), (3,2) and quantities (0,3), (2,2), (3,0). Observation 1 conflicts directly with observation 2 and with observation 3, while 2 and 3 do not conflict directly. There are **two** violating pairs, but the WARP count is **3**.

Two expenditures are treated as equal when they differ by no more than one billionth (`1e-9`) of the budget. This absorbs computer rounding, and because the margin is relative, expressing prices in other units should not change the results (at extreme scales, computer rounding can still have an effect).

## 7. Error messages and common problems

If a data file has problems, the program lists them with line numbers (the first ten) and runs no analysis. Correct the file and start again.

| Message or problem | What to do |
|---|---|
| `python` is not recognized | Reinstall Python and tick **Add python.exe to PATH**, or use `py` instead of `python` on Windows. |
| `No module named 'numpy'` | Run the program with the `.venv` Python, as in section 4. |
| `Failed to import encodings module` | The Python installation is damaged. Reinstall Python. |
| `File not found` | Check the folder and the file name. The `.csv` ending is added for you. |
| `missing value`, `is not a number` | Fill or correct the named cell. |
| `not a multiple of` | A subject block has missing or extra rows, or the number of observations is wrong. |
| `already appears on line` | The same subject and observation occur twice. |
| `observation numbers are not 1, 2, 3, ...` (warning) | The analysis continues. Check that no record is missing. |
| `Error saving Excel file` | Close the workbook in Excel and run again. |

## 8. Limitations

- Format 1 assumes common prices and the same number of observations for every subject. Use format 2 otherwise.
- Format 1 has no subject identifiers, so it cannot detect rows that are in the wrong order or assigned to the wrong subject.
- Run time grows with the cube of the number of observations per subject.
- The program computes WARP, SARP, GARP and the CCEI only. It does not compute other efficiency indices or power measures.

## License

GNU Affero General Public License v3.0. See [LICENSE](LICENSE).

