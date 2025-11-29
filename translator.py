import sys

class Cuadruplo:
    def __init__(self, op, arg1, arg2, res):
        self.op = op
        self.arg1 = arg1
        self.arg2 = arg2
        self.res = res

    def __repr__(self):
        return f"{self.op} {self.arg1} {self.arg2} {self.res}"

class Traductor:
    def __init__(self, archivo_entrada, archivo_salida):
        self.archivo_entrada = archivo_entrada
        self.archivo_salida = archivo_salida
        self.cuadruplos = []
        self.instrucciones = []
        
        # Estado de Asignación de Registros
        self.registros = ['R1', 'R2', 'R3', 'R4']
        self.desc_registros = {r: None for r in self.registros} # Reg -> Variable
        self.desc_variables = {} # Variable -> Reg

    def cargar_cuadruplos(self):
        try:
            with open(self.archivo_entrada, 'r') as f:
                lineas = f.readlines()
                for linea in lineas:
                    partes = linea.strip().split()
                    if not partes: continue
                    
                    op = partes[0]
                    arg1 = None
                    arg2 = None
                    res = None
                    
                    if op == 'LABEL':
                        # LABEL L1
                        if len(partes) > 1: res = partes[1]
                    elif op == '=':
                        # = A B
                        if len(partes) > 1: arg1 = partes[1]
                        if len(partes) > 2: res = partes[2]
                    elif op == 'GOTO':
                        # GOTO L1
                        if len(partes) > 1: res = partes[1]
                    elif op == 'CMP':
                        # CMP A B
                        if len(partes) > 1: arg1 = partes[1]
                        if len(partes) > 2: arg2 = partes[2]
                    elif op in ['JE', 'JNE', 'JG', 'JL']:
                        # JE L1
                        if len(partes) > 1: res = partes[1]
                    elif op.startswith('IF'):
                        # IF< A B L1
                        if len(partes) > 1: arg1 = partes[1]
                        if len(partes) > 2: arg2 = partes[2]
                        if len(partes) > 3: res = partes[3]
                    else:
                        # + A B T1
                        if len(partes) > 1: arg1 = partes[1]
                        if len(partes) > 2: arg2 = partes[2]
                        if len(partes) > 3: res = partes[3]
                        
                    self.cuadruplos.append(Cuadruplo(op, arg1, arg2, res))
            print(f"Se cargaron {len(self.cuadruplos)} cuádruplos.")
        except FileNotFoundError:
            print(f"Error: No se encontró el archivo {self.archivo_entrada}.")
            sys.exit(1)

    def optimizar_cuadruplos(self):
        optimizado = []
        expresiones_vistas = {} # Mapa (op, arg1, arg2) -> resultado_var
        
        for q in self.cuadruplos:
            # 1. Asignación Redundante
            if q.op == '=' and q.arg1 == q.res:
                continue
                
            # 2. Eliminación de Subexpresiones Comunes (CSE)
            if q.op in ['+', '-', '*', '/', '%']:
                clave = (q.op, q.arg1, q.arg2)
                if clave in expresiones_vistas:
                    res_previo = expresiones_vistas[clave]
                    nuevo_q = Cuadruplo('=', res_previo, None, q.res)
                    optimizado.append(nuevo_q)
                    continue
                else:
                    expresiones_vistas[clave] = q.res
            
            # Invalidar CSE si las variables se redefinen
            claves_a_eliminar = []
            for k, v in expresiones_vistas.items():
                # k es (op, arg1, arg2)
                if q.res == k[1] or q.res == k[2]:
                    claves_a_eliminar.append(k)
            
            for k in claves_a_eliminar:
                del expresiones_vistas[k]
                
            optimizado.append(q)
            
        self.cuadruplos = optimizado
        print(f"Optimizado a {len(self.cuadruplos)} cuádruplos.")

    def obtener_reg(self, variable, es_destino=False, reg_excluido=None):
        # 1. Verificar si ya está en un registro
        if variable in self.desc_variables:
            return self.desc_variables[variable]
            
        # 2. Buscar un registro libre
        for r in self.registros:
            if self.desc_registros[r] is None and r != reg_excluido:
                self.desc_registros[r] = variable
                self.desc_variables[variable] = r
                if not es_destino:
                    self.emitir(f"MOV {variable}, {r}", f"Cargar {variable}")
                return r
                
        # 3. Desbordamiento (Spill)
        reg_desborde = None
        for r in self.registros:
            if r != reg_excluido:
                reg_desborde = r
                break
        
        var_desbordada = self.desc_registros[reg_desborde]
        
        self.emitir(f"STORE {reg_desborde}, {var_desbordada}", f"Guardar {var_desbordada} en memoria")
        del self.desc_variables[var_desbordada]
        
        self.desc_registros[reg_desborde] = variable
        self.desc_variables[variable] = reg_desborde
        if not es_destino:
            self.emitir(f"MOV {variable}, {reg_desborde}", f"Cargar {variable}")
            
        return reg_desborde

    def emitir(self, instr, comentario=""):
        self.instrucciones.append(f"{instr:<20} ; {comentario}")

    def generar_ensamblador(self):
        for q in self.cuadruplos:
            op, arg1, arg2, res = q.op, q.arg1, q.arg2, q.res
            
            if op == '+':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1) # Bloquear r1
                self.emitir(f"ADD {r2}, {r1}", f"{res} = {arg1} + {arg2}")
                
                var_vieja = self.desc_registros[r1]
                if var_vieja: del self.desc_variables[var_vieja]
                
                self.desc_registros[r1] = res
                self.desc_variables[res] = r1
                self.emitir(f"STORE {r1}, {res}", "Guardar resultado")

            elif op == '-':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"SUB {r2}, {r1}", f"{res} = {arg1} - {arg2}")
                
                var_vieja = self.desc_registros[r1]
                if var_vieja: del self.desc_variables[var_vieja]
                self.desc_registros[r1] = res
                self.desc_variables[res] = r1
                self.emitir(f"STORE {r1}, {res}", "Guardar resultado")

            elif op == '*':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"MUL {r2}, {r1}", f"{res} = {arg1} * {arg2}")
                
                var_vieja = self.desc_registros[r1]
                if var_vieja: del self.desc_variables[var_vieja]
                self.desc_registros[r1] = res
                self.desc_variables[res] = r1
                self.emitir(f"STORE {r1}, {res}", "Guardar resultado")

            elif op == '/':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"DIV {r2}, {r1}", f"{res} = {arg1} / {arg2}")
                
                var_vieja = self.desc_registros[r1]
                if var_vieja: del self.desc_variables[var_vieja]
                self.desc_registros[r1] = res
                self.desc_variables[res] = r1
                self.emitir(f"STORE {r1}, {res}", "Guardar resultado")
            
            elif op == '%':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"MOD {r2}, {r1}", f"{res} = {arg1} % {arg2}")
                
                var_vieja = self.desc_registros[r1]
                if var_vieja: del self.desc_variables[var_vieja]
                self.desc_registros[r1] = res
                self.desc_variables[res] = r1
                self.emitir(f"STORE {r1}, {res}", "Guardar resultado")

            elif op == '=':
                r1 = self.obtener_reg(arg1)
                self.emitir(f"STORE {r1}, {res}", f"{res} = {arg1}")
                
            elif op == 'CMP':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"CMP {r1}, {r2}", f"Comparar {arg1}, {arg2}")

            elif op == 'IF==':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"CMP {r1}, {r2}", f"Comparar {arg1}, {arg2}")
                self.emitir(f"JE {res}")
            elif op == 'IF<':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"CMP {r1}, {r2}", f"Comparar {arg1}, {arg2}")
                self.emitir(f"JL {res}")
            elif op == 'IF>':
                r1 = self.obtener_reg(arg1)
                r2 = self.obtener_reg(arg2, reg_excluido=r1)
                self.emitir(f"CMP {r1}, {r2}", f"Comparar {arg1}, {arg2}")
                self.emitir(f"JG {res}")
                
            elif op == 'JE':
                self.emitir(f"JE {res}")
            elif op == 'JNE':
                self.emitir(f"JNE {res}")
            elif op == 'JG':
                self.emitir(f"JG {res}")
            elif op == 'JL':
                self.emitir(f"JL {res}")
            elif op == 'GOTO':
                self.emitir(f"JMP {res}")
            elif op == 'LABEL':
                self.instrucciones.append(f"{res}:")
            
            else:
                self.emitir(f"; Operador Desconocido {op}")

    def guardar_salida(self):
        with open(self.archivo_salida, 'w') as f:
            for instr in self.instrucciones:
                f.write(instr + '\n')
        print(f"Salida escrita en {self.archivo_salida}")

if __name__ == "__main__":
    traductor = Traductor("entrada.txt", "codigo_objeto.txt")
    traductor.cargar_cuadruplos()
    traductor.optimizar_cuadruplos()
    traductor.generar_ensamblador()
    traductor.guardar_salida()
