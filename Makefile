.PHONY: test clean lint preview

CXX ?= g++
CXXFLAGS ?= -O2
CXXFLAGS += -std=c++11 -Wall -Wextra -pedantic

TEST_BIN := tests/test_phisifi_core

test: $(TEST_BIN)
	./$(TEST_BIN)

$(TEST_BIN): tests/test_phisifi_core.cpp phisifi_core.cpp phisifi_core.h
	$(CXX) $(CXXFLAGS) -I. tests/test_phisifi_core.cpp phisifi_core.cpp -o $@

lint:
	@if command -v cppcheck >/dev/null 2>&1; then \
		cppcheck --enable=warning,performance,portability --error-exitcode=1 \
			--inline-suppr --suppress=missingIncludeSystem --std=c++11 --quiet \
			phisifi_core.cpp tests/test_phisifi_core.cpp; \
	else \
		echo "cppcheck is not installed; skipping"; \
	fi

preview:
	python3 tools/gen_ui_preview.py

clean:
	rm -f $(TEST_BIN)
