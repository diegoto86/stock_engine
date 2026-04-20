# Diagnóstico actualizado de calidad analítica (v2)

Fecha de actualización: 20 de abril de 2026.

## Resumen ejecutivo

Tras revisar el estado actual del backend (pipeline de jobs, scoring, seasonality y reportes), el motor sigue siendo una buena base MVP, pero para mejorar la **calidad real de selección de oportunidades** conviene atacar primero:

1. **Calibración y validación del score** (hoy es mayormente heurístico y fijo).
2. **Calidad/consistencia de datos de entrada** (fundamentales y news).
3. **Evaluación continua de resultados forward** (medir si el ranking predice retornos ajustados por riesgo).

---

## Lo que mejoró y está bien encaminado

- Orquestación clara con `AnalysisJobService` para flujo diario/semanal/trimestral.
- Separación modular por servicios (`market_data`, `technicals`, `fundamentals`, `news`, `scoring`, `reports`, `seasonality`).
- Persistencia uniforme y upserts consistentes a nivel de repositorio.
- Inclusión de módulo de estacionalidad (`SeasonalityService`) útil para contexto adicional.

---

## Hallazgos actualizados y mejoras recomendadas

## 1) Score más robusto: de reglas fijas a score calibrado por evidencia

### Situación actual
- El score compuesto usa pesos estáticos (0.40/0.45/0.15) y umbrales fijos por métrica.
- El label final (`buy_now`, `watch_closely`, etc.) depende de cortes fijos y no de distribución histórica por sector/régimen.

### Mejora propuesta
- Implementar un **calibrador de score**:
  - Estandarización por sector/industria (z-score o percentiles).
  - Reescalado de cada subscore según su capacidad predictiva histórica (IC, AUC o lift por deciles).
- Guardar en DB el detalle de contribución por feature para mantener interpretabilidad.

### Beneficio
- Menos sesgo estructural y mejor comparabilidad entre sectores muy distintos.

---

## 2) Data Quality Layer antes de puntuar

### Situación actual
- Si faltan datos, varios componentes caen en neutral por diseño (correcto para resiliencia), pero no hay una capa explícita de “calidad del dato del día”.

### Mejora propuesta
- Crear un `DataQualityService` con salida por símbolo:
  - `completeness_score` (porcentaje de campos clave presentes).
  - `staleness_days` por dataset (precios/fundamentales/news).
  - `consistency_flags` (outliers inválidos, ratios imposibles, gaps de OHLCV).
- Incorporar penalización controlada al score si la calidad baja de umbrales mínimos.

### Beneficio
- Se evita rankear alto activos con datos incompletos o envejecidos.

---

## 3) Fundamentales: mayor estabilidad temporal y mayor cobertura útil

### Situación actual
- Se usa `yfinance.Ticker.info` con campos valiosos, pero su cobertura/calidad puede variar por ticker.

### Mejora propuesta
- Añadir métricas derivadas más estables:
  - `earnings_revision_proxy`, `margin_trend`, `leverage_trend`, `fcf_yield` (si hay datos).
- Almacenar metadatos del snapshot: `source`, `asof_date`, `refresh_latency`.
- Definir “mínimo viable de fundamentales” por sector para evitar sesgos de cobertura.

### Beneficio
- Señal fundamental más confiable y menos sensible a ruido puntual del proveedor.

---

## 4) Técnica y régimen de mercado: ampliar señales de riesgo

### Situación actual
- Se usan RSI, SMA, drawdown y volumen relativo; buena base, pero falta capa de régimen/volatilidad.

### Mejora propuesta
- Añadir señales:
  - Volatilidad realizada 20/60d, ATR%, beta vs benchmark.
  - Momentum 1/3/6/12m con control de reversión corta.
  - Trend quality (pendiente SMA200, ratio de días sobre SMA200, ADX-like).
- Crear `market_regime` global (risk-on/risk-off) que ajuste exposición y umbrales.

### Beneficio
- Menos falsos positivos en mercados laterales o altamente volátiles.

---

## 5) Noticias: de keyword matching a señal de evento con confianza

### Situación actual
- Clasificación por diccionarios (`positive`, `caution`, `high_risk`) rápida y transparente, pero limitada semánticamente.

### Mejora propuesta
- Mantener keywords como fallback, pero sumar:
  - deduplicación semántica;
  - score de relevancia por ticker;
  - clasificación de evento/sentimiento con confidence score;
  - decaimiento temporal del impacto (no todas las noticias pesan igual después de varios días).

### Beneficio
- Menor ruido contextual y mejor detección de catalizadores reales.

---

## 6) Backtesting: pasar de simbolo único a cartera rankeada

### Situación actual
- Backtest actual es útil como smoke test estratégico, pero limitado para validar pipeline completo de oportunidades.

### Mejora propuesta
- Implementar backtest portfolio-level:
  - selección top-N por score,
  - rebalanceo semanal/mensual,
  - límites por sector/posición,
  - costos + slippage,
  - análisis por subperiodos (walk-forward).
- Medir performance del sistema de ranking, no solo de una regla por símbolo.

### Beneficio
- Validación más realista del valor del motor de análisis.

---

## 7) Observabilidad analítica y MLOps ligero (aunque sea heurístico)

### Situación actual
- Existen reportes de oportunidades, pero no panel estable de “calidad predictiva histórica del score”.

### Mejora propuesta
- Nuevo dataset de evaluación (`signal_outcomes`) con retornos forward 5/20/60d por snapshot.
- Métricas periódicas:
  - spread top decile vs bottom decile,
  - hit-rate por label,
  - stability score rolling,
  - drift por feature.
- Incluir estas métricas en reportes semanales/trimestrales.

### Beneficio
- Decisiones de mejora basadas en evidencia y no solo intuición.

---

## Roadmap actualizado (prioridad real)

### Fase 1 (1–2 semanas, alto impacto)
1. Crear `DataQualityService` y exponer métricas por símbolo.
2. Guardar outcomes forward para evaluación del score.
3. Agregar costos/slippage al backtest existente.

### Fase 2 (2–4 semanas, consolidación)
1. Recalibrar score por sector/régimen con percentiles.
2. Añadir bloque de volatilidad + momentum multihorizonte.
3. Mejorar agregación de news con confidence + decay.

### Fase 3 (4–8 semanas, validación avanzada)
1. Backtest de cartera top-N con restricciones de riesgo.
2. Dashboard de métricas de calidad predictiva.
3. Comparativa heurístico vs modelo supervisado interpretable (GBDT/logit calibrado).

---

## KPIs recomendados para aceptar cada mejora

- **Lift por deciles**: diferencia de retorno fwd 20d/60d entre decil 10 y decil 1.
- **Precisión por label**: % de `buy_now` con retorno positivo ajustado por volatilidad.
- **Robustez temporal**: consistencia rolling trimestral del lift.
- **Cobertura de datos**: % de símbolos con `completeness_score` >= umbral.
- **Costo de rotación**: performance neta después de slippage y fees.

---

## Conclusión

El proyecto está en una muy buena posición para evolucionar: la arquitectura modular ya permite mejoras iterativas sin romper el flujo principal. El siguiente salto de calidad debe enfocarse en **medición objetiva del poder predictivo**, **calibración del score con datos históricos** y **control explícito de calidad de datos**. Con eso, el ranking de oportunidades pasará de heurístico competente a sistema analítico realmente validado.
