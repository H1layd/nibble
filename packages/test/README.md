# test 0.1.1

```bit
use test;
fn named() {
    do(test.eq("bit", "bit"));
    return true;
}
host {
    do(test.add("addition", () -> test.eq(1 + 1, 2)));
    do(test.add("named function", named));
    num answer = 42;
    do(test.add("closure", () -> test.eq(answer, 42)));
    do(test.add("expected error", () -> test.fails(() -> "bad" >> num)));
    do(test.run());
}
```

A test is a function value with no parameters returning `bool`. Return `true` for
success; `false` or a recoverable error fails the test. Named functions must end
with `return true` (or return an assertion). Closures capture values normally.
Void-returning test callbacks are not part of this package's callback contract.

- `add(name, callback)` registers a test. Tests run in registration order.
- `run()` consumes the registered suite, prints each result and the summary
  `прошло N, упало M`, and exits with status 1 when M is nonzero. An empty suite
  succeeds. A later successful run can register a new suite.
- `eq(actual, expected)` and `ne(actual, expected)` support strings, numbers, and
  bool. Numeric comparisons follow Bit rules, including `num`/`dec` comparisons.
- `is_true(value)` / `is_false(value)` require bool.
- `fails(operation)` succeeds if `recover` catches an error. The operation may
  return any type or nothing.
- `fails_with(operation, message)` also checks the exact error text.

Assertions return `true` on success and raise a recoverable error otherwise.
Reports include the test name and expected/actual values for assertion failures.
Unexpected errors are reported with the test name and original error text. Test
registration and nested `run` calls are rejected while a suite runs. Package
state is single-threaded; register and run tests on one thread.

Callbacks run in registration order. The runner stores callbacks and names in
arrays and releases the suite after run. The empty import and empty run work
without prior registration. See the 10,000-test and ownership regressions.

License: Apache-2.0.
