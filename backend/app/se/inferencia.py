"""Orquestación de la inferencia: hechos → motor → conclusiones → diagnóstico."""
from __future__ import annotations

from app.modelos import Conclusion, Diagnostico, PasoTraza, PerfilCV, VacanteResumen

from .base_conocimiento import kb
from .hechos import MemoriaTrabajo
from .motor import ejecutar
from .reglas import REGLAS

CHIP = {"cubierto": "Cubierto", "inferido": "Inferido", "parcial": "Parcial"}
VISTA = {"cubierto": "cumple", "inferido": "cumple", "parcial": "parcial", "omision": "falta"}


def inferir(perfil: PerfilCV, vacante: VacanteResumen) -> tuple[MemoriaTrabajo, list[PasoTraza]]:
    mem = MemoriaTrabajo(kb=kb(), perfil=perfil, requisitos=list(vacante.requisitos),
                         acepta_pasantes=vacante.acepta_pasantes)
    traza = ejecutar(mem, REGLAS)
    return mem, traza


def conclusiones(mem: MemoriaTrabajo) -> list[Conclusion]:
    salida = []
    for r in mem.requisitos:
        f = mem.finales[r.id]
        chip = CHIP.get(f.estado) or ("Obligatorio" if r.tipo == "obligatorio" else "Deseable")
        salida.append(Conclusion(requisito_id=r.id, titulo=mem.titulo(r), competencia_id=r.competencia_id,
                                 tipo=r.tipo, estado=f.estado, fc=round(f.fc, 2), chip=chip,
                                 evidencia=f.evidencia, explicacion=f.explicacion, reglas=list(f.reglas)))
    return salida


def con_vista_previa(vacante: VacanteResumen, mem: MemoriaTrabajo) -> VacanteResumen:
    reqs = [r.model_copy(update={"vista_previa": VISTA[mem.finales[r.id].estado]})
            for r in vacante.requisitos]
    return vacante.model_copy(update={"requisitos": reqs})


def diagnosticar(perfil: PerfilCV, vacante: VacanteResumen, *, fecha: str, archivo_cv: str,
                 n_preguntas: int) -> Diagnostico:
    from .planificador import planificar
    from .resumen import resumen_plantilla_diagnostico
    from .vacante import avisos_cv_vacante

    mem, traza = inferir(perfil, vacante)
    concl = conclusiones(mem)
    d = mem.dictamen
    assert d is not None  # R10 siempre se dispara
    vac = con_vista_previa(vacante, mem).model_copy(update={"avisos": avisos_cv_vacante(mem)})
    faltantes = sorted((c for c in concl if c.estado in ("parcial", "omision")),
                       key=lambda c: c.tipo != "obligatorio")
    diag = Diagnostico(
        fecha=fecha, archivo_cv=archivo_cv, candidato=perfil.nombre, vacante=vac,
        porcentaje=d.porcentaje, etiqueta=d.etiqueta, grados=d.grados, dictamen=d.dictamen,
        resumen="", resumen_origen="plantilla",
        cumplidos=[c for c in concl if c.estado in ("cubierto", "inferido")],
        faltantes=faltantes, consejos=list(mem.consejos), traza=traza, formula=d.formula,
        plan=planificar(concl, perfil, n_preguntas),
    )
    return diag.model_copy(update={"resumen": resumen_plantilla_diagnostico(diag)})
