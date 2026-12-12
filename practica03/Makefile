CXX := g++
CXXFLAGS := -std=c++17 -Wall -Wextra -O2

BIN_DIR := bin

TARGETS := \
	$(BIN_DIR)/cliente_ej1 \
	$(BIN_DIR)/servidor_ej2 \
	$(BIN_DIR)/servidor_p1 \
	$(BIN_DIR)/cliente_p1 \
	$(BIN_DIR)/servidor_p2 \
	$(BIN_DIR)/cliente_p2 \
	$(BIN_DIR)/servidor_p3 \
	$(BIN_DIR)/cliente_p3

.PHONY: all setup-dirs test clean

all: $(TARGETS) setup-dirs

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(BIN_DIR)/cliente_ej1: ejercicio1_2/cliente_ej1.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/servidor_ej2: ejercicio1_2/servidor_ej2.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/servidor_p1: problema1/servidor_p1.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/cliente_p1: problema1/cliente_p1.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/servidor_p2: problema2/servidor_p2.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/cliente_p2: problema2/cliente_p2.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/servidor_p3: problema3/servidor_p3.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/cliente_p3: problema3/cliente_p3.cpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

setup-dirs:
	chmod +x problema3/setup_dirs.sh
	./problema3/setup_dirs.sh

test: all
	chmod +x tests/run_tests.sh
	./tests/run_tests.sh

clean:
	rm -rf $(BIN_DIR) descargas problema3/servidor_archivos
