#!/usr/bin/env python3
"""
RTM3004 - Diagnóstico TRIGGER + captura CH3
"""
#using conda environmnet: RTM3004
#conda activate rtm3004
#conda install -c conda-forge root


import socket
import time
import numpy as np
import ROOT
        # import numpy as np

import matplotlib.pyplot as plt
import argparse
import uproot  # Para ROOT files
import awkward as ak
import struct
from RTM3004 import RTM3004
import array


def main():

    parser = argparse.ArgumentParser(description="RTM3004 - Read N waveforms")
    parser.add_argument("-n", "--num-events", type=int, default=10, 
                       help="Number of waveforms (default: 10)")
    parser.add_argument("-o", "--output", default="run.root", 
                       help="Output ROOT file (default: run.root)")
    parser.add_argument("-c", "--channel", default="CHAN3", 
                       help="Channel to read (default: CHAN3)")
    parser.add_argument("-b", "--binary", default="ON", 
                       help="Activate Binary (default: ON)")
    args = parser.parse_args()
    print(f"📸 Capturando {args.num_events} waveforms → {args.output}")
    
    IP = "192.168.100.20"
    PORT = 5025
    
    osci = RTM3004(IP,PORT,args.channel,args.binary)
    
    try:
        osci.connect()

        # 🚀 Adquisición
        print("\n🚀 Iniciando RUN...")
        start = time.perf_counter()

        osci.run()
        time.sleep(1)
        waveforms = []
        oldvalues = []
        valid_events = 0
        i = 0
        
        while valid_events < args.num_events:
            print(f"Event {valid_events+1}/{args.num_events}")
            valores = osci.ReadData()
            print(f"✅ {len(valores)} puntos capturados")
            if oldvalues==valores:
                print("Warning: Valores repetidos, skipping event!")
            else:
                oldvalues=valores
                waveforms.append(valores)
                valid_events += 1
            i+=1
            
            
        
        osci.close()
        end = time.perf_counter()
        print(f"Execution time: {end - start:.6f} seconds")

        # waveforms_array = np.stack(waveforms)  # Shape: (N_events, N_points)
        # N_events = waveforms_array.shape[0]
        # N_points = waveforms_array.shape[1]

        # waveforms_array = np.stack(waveforms).astype(np.float32)  # (N_events, N_points)

        # # Convertir a Awkward Array (cada evento = 1 waveform)
        # awk_waveforms = ak.Array([wf for wf in waveforms_array])

        # with uproot.recreate(args.output) as f:
        #     # TTree con rama waveform (array variable length)
        #     tree = f.mktree("IR02", {
        #         "EventNumber": np.arange(len(waveforms_array), dtype=np.int32),
        #         "Sampling": np.full(len(waveforms_array), osci.t_res, dtype=np.float64),
        #         "ADC": awk_waveforms  # ¡Cada entry = 1 waveform completa!
        #     })

        # Tu array: waveforms_array (N_events, N_points)
        waveforms_array = np.stack(waveforms)  # shape: (100, N_points)

        # Crear std::vector<double> por evento
        adc_vector = ROOT.std.vector("double")()

        f = ROOT.TFile(args.output, "RECREATE")
        tree = ROOT.TTree("IR02", "IR02")

        # 1. Branches escalares
#        event_numbers = np.arange(len(waveforms_array), dtype=np.int32)
#        sampling = np.full(len(waveforms_array), osci.t_res, dtype=np.float64)

        event_number = array.array('i', [0])   # int32
        sampling    = array.array('d', [0.0]) # double
        tree.Branch("EventNumber", event_number, "EventNumber/I")
        tree.Branch("Sampling", sampling, "Sampling/D")

        # 2. Branch std::vector<double> ADC
        adc_branch = tree.Branch("ADC", adc_vector)

        # 3. LLENAR evento por evento
        for i in range(len(waveforms_array)):
            adc_vector.clear()
            event_number[0]=i
            sampling[0]=osci.t_res
            for val in waveforms_array[i]:
                adc_vector.push_back(float(val))
                        
            # Fill tree
            tree.Fill()

        # 4. Guardar
        tree.Write()
        f.Close()

        print(f"✅ TTree guardado: {args.output}")


        plt.figure(figsize=(12,6))
        for i, w in enumerate(waveforms[:50]):  # Solo primeras 5
            plt.plot(w, alpha=0.7, label=f'Ev{i+1}')
        plt.legend()
        plt.savefig("quick_plot.png")
        plt.show()
        # print("📸 SINGLE...")
        # scpi_write(sock, "SING")
        # time.sleep(3)  # Esperar captura
        
        # status = scpi_query(sock, "STAT:OPER?")
        # print("Status final:", status)
        
        # # 📡 Leer waveform CH3
        # print("📥 Capturando CH3...")
        # scpi_write(sock, "FORM ASC")
        # time.sleep(0.5)
        # waveform = scpi_query(sock, "CHAN3:DATA?", 10.0)
        # print(f"Raw data: {len(waveform)} chars")
        
        # if len(waveform.split(',')) > 100:
        #     values = np.array([float(x) for x in waveform.split(',') if x.strip()])
        #     print(f"✅ {len(values)} puntos capturados")
            
        #     plt.figure(figsize=(12, 6))
        #     plt.plot(values)
        #     plt.title('RTM3004 CH3 - Captura automática')
        #     plt.ylabel('Voltaje (V)')
        #     plt.xlabel('Muestra')
        #     plt.grid(True, alpha=0.3)
        #     plt.show()
        # else:
        #     print("❌ Sin datos suficientes")
        
            
#    except Exception as e:
#        print(f"❌ Error: {e}")
    finally:
        osci.sock.close()
        print("🔌 Desconectado")

if __name__ == "__main__":
    main()
