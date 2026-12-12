#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cctype>
#include <cerrno>
#include <csignal>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

constexpr int PUERTO_DEFECTO = 3003;
constexpr size_t CHUNK_SIZE = 1024;
constexpr size_t MAX_LINEA = 4096;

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

bool es_ruta_segura(const std::string& req) {
    if (req.empty() || req[0] == '/') return false;
    if (req.find("..") != std::string::npos) return false;
    return true;
}

bool localizar_archivo(const fs::path& base_dir, const std::string& nombre, fs::path& encontrado, std::string& error) {
    if (!es_ruta_segura(nombre)) {
        error = "Ruta invalida o no permitida";
        return false;
    }

    std::error_code ec;
    fs::path directa = base_dir / nombre;
    if (fs::exists(directa, ec) && !ec && fs::is_regular_file(directa, ec) && !ec) {
        encontrado = directa;
        return true;
    }

    // Si no contiene '/', buscar en los subdirectorios (dir1..dir5)
    if (nombre.find('/') == std::string::npos && fs::exists(base_dir, ec) && !ec) {
        for (fs::recursive_directory_iterator it(base_dir, ec), end; it != end && !ec; it.increment(ec)) {
            std::error_code entry_ec;
            if (it->is_regular_file(entry_ec) && !entry_ec && it->path().filename() == nombre) {
                encontrado = it->path();
                return true;
            }
        }
    }

    error = "Archivo no encontrado en el servidor: " + nombre;
    return false;
}

bool preparar_archivo(const fs::path& base_dir, const std::string& peticion, std::string& contenido, std::string& encabezado) {
    std::istringstream iss(peticion);
    std::string cmd, archivo, perm_token;
    iss >> cmd >> archivo >> perm_token;

    if (cmd != "GET" || archivo.empty()) {
        encabezado = "ERROR: Formato de peticion invalido. Use: GET <archivo> PERM_WRITE:<OK|DENIED>\n";
        return false;
    }

    if (perm_token != "PERM_WRITE:OK") {
        encabezado = "ERROR: Permiso de escritura denegado en el cliente (" + perm_token + "). Transferencia cancelada.\n";
        return false;
    }

    fs::path ruta_archivo;
    std::string err;
    if (!localizar_archivo(base_dir, archivo, ruta_archivo, err)) {
        encabezado = "ERROR: " + err + "\n";
        return false;
    }

    if (access(ruta_archivo.c_str(), R_OK) != 0) {
        encabezado = "ERROR: El servidor no tiene permiso de lectura sobre el archivo\n";
        return false;
    }

    std::ifstream ifs(ruta_archivo, std::ios::binary);
    if (!ifs) {
        encabezado = "ERROR: No se pudo abrir el archivo en el servidor\n";
        return false;
    }

    std::ostringstream buffer;
    buffer << ifs.rdbuf();
    contenido = buffer.str();
    encabezado = "OK " + std::to_string(contenido.size()) + "\n";
    return true;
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

bool recibir_linea_tcp(int sock, std::string& linea, size_t max_len = MAX_LINEA) {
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
            return false;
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

int main(int argc, char* argv[]) {
    std::signal(SIGPIPE, SIG_IGN);
    struct sigaction sa{};
    sa.sa_handler = manejar_senal;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, nullptr);
    sigaction(SIGTERM, &sa, nullptr);

    int puerto = PUERTO_DEFECTO;
    bool usar_tcp = true;
    fs::path base_dir = fs::exists("servidor_archivos") ? fs::path("servidor_archivos")
                                                        : fs::path("problema3/servidor_archivos");

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--udp") {
            usar_tcp = false;
        } else if (arg == "--tcp") {
            usar_tcp = true;
        } else if (arg == "--puerto") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --puerto\n";
                return 1;
            }
            if (!parsear_puerto(argv[++i], puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[i] << "\n";
                return 1;
            }
        } else if (arg == "--dir") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --dir\n";
                return 1;
            }
            base_dir = argv[++i];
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
        std::cout << "[Servidor P3 - Archivos TCP] Escuchando en puerto " << puerto
                  << " (dir: " << base_dir << ")...\n" << std::flush;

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
                std::string contenido, encabezado;
                bool ok = preparar_archivo(base_dir, peticion, contenido, encabezado);
                std::cout << "[TCP " << ip_cliente << "] \"" << peticion << "\" -> " << encabezado << std::flush;

                if (!enviar_todo_tcp(conn, encabezado.c_str(), encabezado.size())) {
                    std::cerr << "[TCP " << ip_cliente << "] Error al enviar encabezado\n";
                } else if (ok && !contenido.empty()) {
                    if (!enviar_todo_tcp(conn, contenido.data(), contenido.size())) {
                        std::cerr << "[TCP " << ip_cliente << "] Error al enviar contenido\n";
                    }
                }
            }
            close(conn);
        }
    } else {
        std::cout << "[Servidor P3 - Archivos UDP] Escuchando en puerto " << puerto
                  << " (dir: " << base_dir << ")...\n" << std::flush;

        while (ejecutando) {
            char buffer[2048]{};
            sockaddr_in cliente{};
            socklen_t tam_cliente = sizeof(cliente);
            ssize_t recibidos = recvfrom(
                sock,
                buffer,
                sizeof(buffer) - 1,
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

            std::string contenido, encabezado;
            bool ok = preparar_archivo(base_dir, peticion, contenido, encabezado);
            std::cout << "[UDP " << ip_cliente << "] \"" << peticion << "\" -> " << encabezado << std::flush;

            if (sendto(sock, encabezado.c_str(), encabezado.size(), 0,
                       reinterpret_cast<const sockaddr*>(&cliente), tam_cliente) < 0) {
                std::perror("sendto(encabezado)");
                continue;
            }

            if (ok) {
                size_t offset = 0;
                while (offset < contenido.size()) {
                    size_t chunk = std::min(CHUNK_SIZE, contenido.size() - offset);
                    if (sendto(sock, contenido.data() + offset, chunk, 0,
                               reinterpret_cast<const sockaddr*>(&cliente), tam_cliente) < 0) {
                        std::perror("sendto(chunk)");
                        break;
                    }
                    offset += chunk;
                    if (offset < contenido.size()) {
                        usleep(100);
                    }
                }
            }
        }
    }

    close(sock);
    return 0;
}
