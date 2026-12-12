#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <cmath>
#include <csignal>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

constexpr int PUERTO_DEFECTO = 3002;
constexpr size_t TAM_MAX = 4096;

volatile sig_atomic_t ejecutando = 1;

void manejar_senal(int) {
    ejecutando = 0;
}

bool parsear_puerto(const std::string& s, int& puerto_out) {
    if (s.empty()) return false;
    for (unsigned char c : s) {
        if (!std::isdigit(c)) return false;
    }
    try {
        long val = std::stol(s);
        if (val < 1 || val > 65535) return false;
        puerto_out = static_cast<int>(val);
        return true;
    } catch (...) {
        return false;
    }
}

bool enviar_todo_tcp(int sock, const char* data, size_t len) {
    size_t enviado = 0;
    while (enviado < len) {
        ssize_t n = send(sock, data + enviado, len - enviado, 0);
        if (n < 0) {
            if (errno == EINTR) continue;
            return false;
        }
        if (n == 0) return false;
        enviado += static_cast<size_t>(n);
    }
    return true;
}

bool recibir_linea_tcp(int sock, std::string& linea, size_t max_len = TAM_MAX) {
    linea.clear();
    char ch = 0;
    while (linea.size() < max_len) {
        ssize_t n = recv(sock, &ch, 1, 0);
        if (n < 0) {
            if (errno == EINTR) {
                if (!ejecutando) return false;
                continue;
            }
            return false;
        }
        if (n == 0) {
            return false;  // EOF prematuro sin '\n'
        }
        if (ch == '\n') {
            while (!linea.empty() && linea.back() == '\r') {
                linea.pop_back();
            }
            return true;
        }
        linea.push_back(ch);
    }
    return false;
}

std::string a_minusculas(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return s;
}

std::string procesar_operacion(const std::string& peticion) {
    std::istringstream iss(peticion);
    std::string op;
    if (!(iss >> op)) {
        return "ERROR: Peticion vacia";
    }
    op = a_minusculas(op);

    std::vector<double> nums;
    std::string token;
    while (iss >> token) {
        try {
            size_t idx = 0;
            double val = std::stod(token, &idx);
            if (idx != token.size() || !std::isfinite(val)) {
                return "ERROR: Valor numerico invalido: " + token;
            }
            nums.push_back(val);
        } catch (...) {
            return "ERROR: Valor numerico invalido: " + token;
        }
    }

    if (nums.empty()) {
        return "ERROR: Debe proporcionar al menos un numero";
    }

    double resultado = nums[0];
    if (op == "suma" || op == "+") {
        for (size_t i = 1; i < nums.size(); ++i) {
            resultado += nums[i];
        }
    } else if (op == "resta" || op == "-") {
        for (size_t i = 1; i < nums.size(); ++i) {
            resultado -= nums[i];
        }
    } else if (op == "multiplicacion" || op == "mult" || op == "*") {
        for (size_t i = 1; i < nums.size(); ++i) {
            resultado *= nums[i];
        }
    } else if (op == "division" || op == "div" || op == "/") {
        for (size_t i = 1; i < nums.size(); ++i) {
            if (nums[i] == 0.0) {
                return "ERROR: Division entre cero";
            }
            resultado /= nums[i];
        }
    } else {
        return "ERROR: Operacion no soportada (" + op + "). Use suma, resta, multiplicacion o division";
    }

    if (!std::isfinite(resultado)) {
        return "ERROR: Resultado numerico fuera de rango";
    }

    std::ostringstream oss;
    oss << "OK " << std::setprecision(10) << resultado;
    return oss.str();
}

int main(int argc, char* argv[]) {
    std::signal(SIGPIPE, SIG_IGN);
    struct sigaction sa{};
    sa.sa_handler = manejar_senal;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, nullptr);
    sigaction(SIGTERM, &sa, nullptr);

    int puerto = PUERTO_DEFECTO;
    bool usar_tcp = false;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--tcp") {
            usar_tcp = true;
        } else if (arg == "--udp") {
            usar_tcp = false;
        } else if (arg == "--puerto") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --puerto\n";
                return 1;
            }
            if (!parsear_puerto(argv[++i], puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[i] << "\n";
                return 1;
            }
        } else if (arg[0] == '-') {
            std::cerr << "Opcion desconocida: " << arg << "\n";
            return 1;
        } else {
            if (!parsear_puerto(arg, puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << arg << "\n";
                return 1;
            }
        }
    }

    int tipo_socket = usar_tcp ? SOCK_STREAM : SOCK_DGRAM;
    int sock = socket(AF_INET, tipo_socket, 0);
    if (sock < 0) {
        std::perror("socket");
        return errno;
    }

    int opt = 1;
    if (setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0) {
        std::perror("setsockopt(SO_REUSEADDR)");
    }

    sockaddr_in direc{};
    direc.sin_family = AF_INET;
    direc.sin_port = htons(static_cast<uint16_t>(puerto));
    direc.sin_addr.s_addr = INADDR_ANY;

    if (bind(sock, reinterpret_cast<const sockaddr*>(&direc), sizeof(direc)) < 0) {
        std::perror("bind");
        close(sock);
        return errno;
    }

    if (usar_tcp) {
        if (listen(sock, 16) < 0) {
            std::perror("listen");
            close(sock);
            return errno;
        }
        std::cout << "[Servidor P2 - Calculadora TCP] Escuchando en puerto " << puerto << "...\n" << std::flush;

        while (ejecutando) {
            sockaddr_in cliente{};
            socklen_t tam_cliente = sizeof(cliente);
            int conn = accept(sock, reinterpret_cast<sockaddr*>(&cliente), &tam_cliente);
            if (conn < 0) {
                if (errno == EINTR && !ejecutando) break;
                std::perror("accept");
                continue;
            }

            char ip_cliente[INET_ADDRSTRLEN]{};
            inet_ntop(AF_INET, &cliente.sin_addr, ip_cliente, sizeof(ip_cliente));

            std::string peticion;
            if (recibir_linea_tcp(conn, peticion)) {
                std::string respuesta = procesar_operacion(peticion);
                std::cout << "[TCP " << ip_cliente << ":" << ntohs(cliente.sin_port) << "] \""
                          << peticion << "\" -> " << respuesta << "\n" << std::flush;

                respuesta += "\n";
                if (!enviar_todo_tcp(conn, respuesta.c_str(), respuesta.size())) {
                    std::cerr << "[TCP " << ip_cliente << "] Error al enviar respuesta\n";
                }
            }
            close(conn);
        }
    } else {
        std::cout << "[Servidor P2 - Calculadora UDP] Escuchando en puerto " << puerto << "...\n" << std::flush;

        while (ejecutando) {
            char buffer[TAM_MAX]{};
            sockaddr_in cliente{};
            socklen_t tam_cliente = sizeof(cliente);

            ssize_t recibidos = recvfrom(
                sock,
                buffer,
                TAM_MAX - 1,
                0,
                reinterpret_cast<sockaddr*>(&cliente),
                &tam_cliente
            );
            if (recibidos < 0) {
                if (errno == EINTR && !ejecutando) break;
                std::perror("recvfrom");
                continue;
            }

            buffer[recibidos] = '\0';
            std::string peticion(buffer);
            while (!peticion.empty() && (peticion.back() == '\n' || peticion.back() == '\r')) {
                peticion.pop_back();
            }

            char ip_cliente[INET_ADDRSTRLEN]{};
            inet_ntop(AF_INET, &cliente.sin_addr, ip_cliente, sizeof(ip_cliente));

            std::string respuesta = procesar_operacion(peticion);
            std::cout << "[UDP " << ip_cliente << ":" << ntohs(cliente.sin_port) << "] \""
                      << peticion << "\" -> " << respuesta << "\n" << std::flush;

            if (sendto(
                    sock,
                    respuesta.c_str(),
                    respuesta.size() + 1,
                    0,
                    reinterpret_cast<const sockaddr*>(&cliente),
                    tam_cliente
                ) < 0) {
                std::perror("sendto");
            }
        }
    }

    close(sock);
    return 0;
}
