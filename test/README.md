# Tests

## Writing Tests

Place test files in this directory, using file names that start with `test_`.

## Running Tests

```bash
# Run all tests
PYTHONPATH=src python -m unittest discover test -v

# Run core tests only
PYTHONPATH=src python -m unittest test.test_pyModbusPollDevice -v

# Run GUI tests only
PYTHONPATH=src python -m unittest test.test_gui -v
```

## Test Coverage

- **Core (39 tests)**: Data conversion, register parsing, enum handling, offset logic, argument parsing, error scenarios
- **GUI (7 tests)**: Input validation, path abbreviation, header updates
