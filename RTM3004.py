
import socket
import time
import numpy as np
import matplotlib.pyplot as plt
import argparse
import awkward as ak
import struct


class RTM3004:

    def __init__(self, IP, PORT,CHANNEL, BINARY="ON"):
        self.IP = IP
        self.PORT = PORT
        self.channel = CHANNEL
        self.binary = BINARY

    def scpi_write(self, cmd):
        self.sock.send((cmd + "\n").encode('ascii'))

    def scpi_query(self, cmd, timeout=10):
        # Enviar comando
        self.scpi_write(cmd)
        
        # Leer respuesta
        self.sock.settimeout(timeout)
        data = b""
        while True:
            try:
                chunk = self.sock.recv(1024)
                if not chunk:
                    break
                data += chunk
                if b'\n' in chunk:  # Fin de mensaje detectado
                    break
            except TimeoutError:
                break
        response = data.decode('ascii').strip()
        
        # Pequeña pausa antes de leer errores
        time.sleep(0.1)
        
        # Consultar errores en el instrumento
        self.scpi_write( "SYST:ERR?")
        self.sock.settimeout(2)
        err_data = b""
        while True:
            try:
                chunk = self.sock.recv(1024)
                if not chunk:
                    break
                err_data += chunk
                if b'\n' in chunk:
                    break
            except TimeoutError:
                break
        error_response = err_data.decode('ascii').strip()
        
        # Evaluar si hubo error
        if not error_response.startswith('0'):
            print(f"❌ Error tras comando '{cmd}': {error_response}")
            return None
        
        # Si no hay error, devolver respuesta normal
        return response
    
    # def scpi_query_data(self, cmd, timeout=10):
    #     # Enviar comando
    #     self.scpi_write( cmd)
        
    #     # Leer respuesta
    #     self.sock.settimeout(timeout)
    #     data = b""
    #     while True:
    #         try:
    #             chunk = self.sock.recv(1024)
    #             if not chunk:
    #                 print("No more data received")
    #                 break
    #             data += chunk
    #             if b'\n' in chunk:  # Fin de mensaje detectado
    #                 print(chunk)
    #                 print("Newline detected in data")
    #                 break
    #         except TimeoutError:
    #             print("TimeoutError during data reception")
    #             break
    #     return data
    def scpi_query_data(self, cmd, timeout=10):
        """
        Envía 'cmd' y lee UN bloque IEEE 488.2: #nLLLL<data>
        Acumula hasta tener exactamente LLLL bytes de datos.
        Ignora '\n' sueltos ANTES del header.
        """
        import socket

        self.scpi_write(cmd)
        self.sock.settimeout(timeout)

        # 1) Saltar '\n' previos
        first = b""
        while True:
            b1 = self.sock.recv(1)
            if not b1:
                raise RuntimeError("Conexión cerrada antes del header IEEE")
            if b1 != b"\n":
                first = b1
                break

        # 2) Leer header '#n'
        header = first
        while len(header) < 2:
            chunk = self.sock.recv(2 - len(header))
            if not chunk:
                raise RuntimeError("Conexión cerrada al leer header")
            header += chunk

        if header[0:1] != b"#":
            raise RuntimeError(f"Respuesta no IEEE, empieza con: {header!r}")

        # 3) Leer nº de dígitos de longitud
        n_digits = int(chr(header[1]))

        # 4) Leer LLLL (n_digits bytes ASCII)
        len_bytes = b""
        while len(len_bytes) < n_digits:
            chunk = self.sock.recv(n_digits - len(len_bytes))
            if not chunk:
                raise RuntimeError("Conexión cerrada al leer longitud")
            len_bytes += chunk

        data_length = int(len_bytes.decode("ascii"))

        # 5) Leer exactamente data_length bytes
        data = b""
        while len(data) < data_length:
            chunk = self.sock.recv(min(4096, data_length - len(data)))
            if not chunk:
                raise RuntimeError(
                    f"Conexión cerrada leyendo datos: esperados {data_length}, recibidos {len(data)}"
                )
            data += chunk

        # 6) Consumir '\n' final si existe (sin mezclarlo con data)
        try:
            self.sock.settimeout(0.1)
            tail = self.sock.recv(1)
            # opcional: if tail not in (b"", b"\n"): print("raro:", tail)
        except socket.timeout:
            pass

        # Devuelve bloque completo: header + LLLL + data
        return header + len_bytes + data


    def diagnostic(self):
        print("\n🔍 DIAGNÓSTICO RTM3004:")
        
        print("0. CHECK ERRORRS:", self.scpi_query( "SYST:ERR:ALL?"))
        print("0. Clear buffer:", self.scpi_query( "*CLS"))
        print("1. IDN:", self.scpi_query( "*IDN?"))
        print("2. Estado:", self.scpi_query( "STAT:OPER?"))
        print("3. CH1:", self.scpi_query("CHAN1:STAT?"))
        print("4. CH2:", self.scpi_query("CHAN2:STAT?"))
        print("5. CH3:", self.scpi_query( "CHAN3:STAT?"))
        print("6. CH4:", self.scpi_query("CHAN4:STAT?"))
        print("Configuración:")
        print("  Data format:", self.scpi_query("FORM?"))   
        print("  CH3 scale (V):", self.scpi_query("CHAN3:SCAL?"))
        print(" Timescale: ",self.scpi_query("TIM:SCAL?"))
        self.t_acq = float(self.scpi_query( "TIM:ACQT?"))
        self.t_res = float(self.scpi_query("CHAN3:DATA:XINC?")) 
    #CHAN:DATA:XINC?           // Read time between two adjacent samples				
        print(" t_acq: ",self.t_acq) #Window length
        print(" t_res: ",self.t_res) #Time resolution between sammples.
        self.n_samples=self.t_acq / self.t_res
        print(" n_samples: ",self.n_samples) #Time resolution between sammples.

#     def parse_waveform_binary(self,data):
#         """Parsea RTM3004 #548000 → 12000 float32"""

#         # Antes: assert data[0:1] == b'#' 
#         if not data or data[0:1] != b'#':
#             raise ValueError(f"Respuesta no es bloque IEEE: {data[:16]!r}")        n_digits = int(data[1:2])
#         data_length = int(data[2:2 + n_digits])

#         print("Bytes de datos:", data_length)

#         # 2. Extraer bloque binario real
#         binary_block = data[2 + n_digits : 2 + n_digits + data_length]

#         # 3. Convertir en floats IEEE754
# #        num_values = data_length // 4
# #        values = struct.unpack('>' + 'f' * num_values, binary_block)  
#         num_values = len(binary_block) // 4
#         values = struct.unpack('>' + 'f' * num_values, binary_block[:4*num_values])
#         # '>' = big endian (típico de instrumentos SCPI)
#     #    print(values)
        # return values
    def parse_waveform_binary(self, data):

        if not data or data[0:1] != b"#":
            raise ValueError(f"Respuesta no es bloque IEEE: {data[:32]!r}")
        n_digits = int(data[1:2])
        data_length = int(data[2:2 + n_digits])

        binary_block = data[2 + n_digits : 2 + n_digits + data_length]

        num_values = len(binary_block) // 4
        values = struct.unpack(">" + "f" * num_values, binary_block[:4*num_values])
        return values
           
    def connect(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(10.0)
        self.sock.connect((self.IP, self.PORT))
        print("✅ Conectado al RTM3004")
        print("1. IDN:", self.scpi_query("*IDN?"))
        
        # 🔍 DIAGNÓSTICO COMPLETO DEL TRIGGER
        print("\n🔍 === DIAGNÓSTICO ===")
        self.diagnostic()
        if(self.binary=="ON"):
            print("Let's go BINARY!" )
            self.scpi_query("FORM REAL")
        else:
            self.scpi_query("FORM ASC")
 
    def run(self):
        self.scpi_write( "ACQ:NSIN:COUN 10")
        self.scpi_write( "RUN")
 
    def close(self):
        self.scpi_query("STOP")
        self.sock.close()

    def ReadData(self):
        if(self.binary=="OFF"):
            waveform = self.scpi_query(f"{self.channel}:DATA?", 8)
            valores = np.array([float(x) for x in waveform.split(',') if x.strip()])
        else:
            waveform = self.scpi_query_data(f"{self.channel}:DATA?", 8)
            #print(waveform)

            # n_digits = int(chr(waveform[1]))
            # declared = int(waveform[2:2+n_digits].decode("ascii"))
            # real = len(waveform) - (2 + n_digits)
            # if real != declared:
            #     print(f"⚠️ Bloque truncado: header={declared}, real={real}")
            valores = self.parse_waveform_binary(waveform)
        return valores
    