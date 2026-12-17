.PHONY: validate test catalogue
validate: build/inspect
	python3 tools/catalogue.py

test: build/inspect
	python3 -m unittest discover -s tests -v

catalogue: build/inspect
	python3 tools/catalogue.py --publish

build/inspect: tools/inspect.cpp vendor/karaoke/* vendor/update/*
	mkdir -p build
	$(CXX) -std=c++20 -Wall -Wextra -O2 -Ivendor tools/inspect.cpp vendor/karaoke/*.cpp -x c++ vendor/update/self_update_sha256.c -o $@
