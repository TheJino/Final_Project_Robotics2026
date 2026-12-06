# Compiles the teammate's QuadTree.cpp unmodified (code/teammate_phase12/source/Base) with the benchmark.
QT_DIR ?= $(CURDIR)/../teammate_phase12/source/Base
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra -I$(QT_DIR)
query_cost: query_cost.cpp $(QT_DIR)/QuadTree.cpp $(QT_DIR)/QuadTree.h
	g++ $(CXXFLAGS) -fno-access-control -c query_cost.cpp -o query_cost.o
	g++ $(CXXFLAGS) -c $(QT_DIR)/QuadTree.cpp -o QuadTree.o
	g++ query_cost.o QuadTree.o -o query_cost
clean:
	rm -f *.o query_cost
