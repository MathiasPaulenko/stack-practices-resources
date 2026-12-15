package main

import (
	"fmt"
	"strings"

	"example.com/go-rest-api-gin/lab"
)

const (
	svgInk    = "#101828"
	svgGray   = "#667085"
	svgBorder = "#d0d5dd"
	svgPanel  = "#f8fafc"
	svgBlue   = "#175cd3"
	svgGreen  = "#16803c"
	svgOrange = "#b54708"
	svgPurple = "#6941c6"
	svgRed    = "#b42318"
)

type svgCopy struct {
	generated          string
	middlewareTitle    string
	middlewareSubtitle string
	middlewareCaption  string
	edgeCasesTitle     string
	withNextNote       string
	noNextNote         string
	abortNote          string
	postHandler        string
	handlerRuns        string
	handlerSkipped     string
	clientEmpty        string
	globalLane         string
	groupLane          string
	routeLane          string
	handlerLane        string
	shutdownTitle      string
	shutdownSubtitle   string
	shutdownCallout    string
	clientLane         string
	shutdownLane       string
	clientBar          string
	handlerBar         string
	shutdownBar        string
	elapsed            string
	middlewareSource   string
	shutdownSource     string
	entered            string
	unwound            string
}

func copyForLanguage(lang string) svgCopy {
	if lang == "es" {
		return svgCopy{
			generated:          "Generado desde evidence/results.json · %s · Gin %s",
			middlewareTitle:    "Orden de middleware medido en Gin",
			middlewareSubtitle: "traza scope-order y los casos borde que cambian la cadena",
			middlewareCaption:  "Camino observado: entra global → grupo → ruta, ejecuta el handler y desenrolla en reverso.",
			edgeCasesTitle:     "Qué cambian los casos borde",
			withNextNote:       "la fase post-handler sí se ejecuta",
			noNextNote:         "el handler igualmente corre; no hay fase posterior",
			abortNote:          "handler omitido; cliente recibe 200 con body vacío",
			postHandler:        "post-handler",
			handlerRuns:        "handler corre",
			handlerSkipped:     "handler omitido",
			clientEmpty:        "cliente: 200 vacío",
			globalLane:         "global",
			groupLane:          "grupo",
			routeLane:          "ruta",
			handlerLane:        "handler",
			shutdownTitle:      "SIGTERM con una request en vuelo",
			shutdownSubtitle:   "tiempos medidos desde client-started; esta corrida retuvo la request ~%d ms",
			shutdownCallout:    "Shutdown espera mientras el handler sigue bloqueado",
			clientLane:         "cliente",
			shutdownLane:       "shutdown",
			clientBar:          "request del cliente",
			handlerBar:         "handler bloqueado",
			shutdownBar:        "Shutdown en espera",
			elapsed:            "%d ms",
			middlewareSource:   "fuente: matriz middleware medida",
			shutdownSource:     "fuente: timeline de shutdown medido",
			entered:            "entra",
			unwound:            "sale",
		}
	}
	return svgCopy{
		generated:          "Generated from evidence/results.json · %s · Gin %s",
		middlewareTitle:    "Measured Gin middleware execution order",
		middlewareSubtitle: "scope-order trace plus the edge cases that change the chain",
		middlewareCaption:  "Observed path: enter global → group → route, run the handler, then unwind in reverse.",
		edgeCasesTitle:     "What the edge cases change",
		withNextNote:       "post-handler logic runs",
		noNextNote:         "the handler still runs; no after phase",
		abortNote:          "handler skipped; client gets 200 with an empty body",
		postHandler:        "post-handler",
		handlerRuns:        "handler runs",
		handlerSkipped:     "handler skipped",
		clientEmpty:        "client: empty 200",
		globalLane:         "global",
		groupLane:          "group",
		routeLane:          "route",
		handlerLane:        "handler",
		shutdownTitle:      "SIGTERM while a request is in flight",
		shutdownSubtitle:   "elapsed time measured from client-started; this run held the request for ~%d ms",
		shutdownCallout:    "Shutdown waits while the handler remains blocked",
		clientLane:         "client",
		shutdownLane:       "shutdown",
		clientBar:          "client request",
		handlerBar:         "blocked handler",
		shutdownBar:        "Shutdown waiting",
		elapsed:            "%d ms",
		middlewareSource:   "source: measured middleware matrix",
		shutdownSource:     "source: measured shutdown timeline",
		entered:            "enter",
		unwound:            "unwind",
	}
}

type svgWriter struct {
	b strings.Builder
}

func (w *svgWriter) add(format string, args ...any) {
	fmt.Fprintf(&w.b, format, args...)
	w.b.WriteByte('\n')
}

func (w *svgWriter) text(x, y float64, size int, weight, fill, anchor, value string) {
	if anchor == "" {
		anchor = "start"
	}
	if weight == "" {
		weight = "400"
	}
	w.add(`<text x="%.1f" y="%.1f" text-anchor="%s" font-family="Arial, sans-serif" font-size="%d" font-weight="%s" fill="%s">%s</text>`, x, y, anchor, size, weight, fill, escapeXML(value))
}

func escapeXML(value string) string {
	value = strings.ReplaceAll(value, "&", "&amp;")
	value = strings.ReplaceAll(value, "<", "&lt;")
	value = strings.ReplaceAll(value, ">", "&gt;")
	return value
}

func svgHeader(w *svgWriter, width, height int, title, subtitle string) {
	w.add(`<?xml version="1.0" encoding="UTF-8"?>`)
	w.add(`<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">`, width, height, width, height)
	w.add(`<rect width="100%%" height="100%%" fill="#ffffff"/>`)
	w.text(28, 36, 22, "700", svgInk, "", title)
	w.text(28, 60, 12, "", svgGray, "", subtitle)
}

func writeEvidenceVisuals(evidence lab.Evidence) {
	for _, lang := range []string{"en", "es"} {
		suffix := ""
		if lang == "es" {
			suffix = ".es"
		}
		writeText("evidence/middleware-flow"+suffix+".svg", renderMiddlewareFlow(evidence, copyForLanguage(lang), false))
		writeText("evidence/middleware-flow-mobile"+suffix+".svg", renderMiddlewareFlow(evidence, copyForLanguage(lang), true))
		writeText("evidence/shutdown-timeline"+suffix+".svg", renderShutdownTimeline(evidence, copyForLanguage(lang), false))
		writeText("evidence/shutdown-timeline-mobile"+suffix+".svg", renderShutdownTimeline(evidence, copyForLanguage(lang), true))
	}
}

func scopeOrderEvents(evidence lab.Evidence) []string {
	for _, row := range evidence.Middleware {
		if row.Name == "scope-order" && len(row.Events) > 0 {
			return row.Events
		}
	}
	return []string{"global-before", "group-before", "route-before", "handler", "route-after", "group-after", "global-after"}
}

func laneForScopeEvent(event string, copy svgCopy) (string, string, int) {
	switch {
	case strings.HasPrefix(event, "global"):
		return copy.globalLane, svgBlue, 0
	case strings.HasPrefix(event, "group"):
		return copy.groupLane, svgPurple, 1
	case strings.HasPrefix(event, "route"):
		return copy.routeLane, svgOrange, 2
	default:
		return copy.handlerLane, svgGreen, 3
	}
}

func splitEventLabel(event string) (string, string) {
	parts := strings.Split(event, "-")
	if len(parts) == 1 {
		return event, ""
	}
	if len(parts) == 2 {
		return parts[0], parts[1]
	}
	return strings.Join(parts[:len(parts)-1], "-"), parts[len(parts)-1]
}

func renderMiddlewareFlow(evidence lab.Evidence, copy svgCopy, mobile bool) string {
	if mobile {
		return renderMiddlewareFlowMobile(evidence, copy)
	}
	width, height := 960, 680
	var w svgWriter
	subtitle := fmt.Sprintf(copy.generated, evidence.GoVersion, evidence.GinVersion)
	svgHeader(&w, width, height, copy.middlewareTitle, subtitle)
	w.add(`<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="%s"/></marker></defs>`, svgGray)

	w.add(`<rect x="24" y="82" width="912" height="306" rx="14" fill="%s" stroke="%s"/>`, svgPanel, svgBorder)
	events := scopeOrderEvents(evidence)
	laneY := []int{142, 202, 262, 322}
	laneNames := []string{copy.globalLane, copy.groupLane, copy.routeLane, copy.handlerLane}
	laneColors := []string{svgBlue, svgPurple, svgOrange, svgGreen}
	for i, name := range laneNames {
		y := float64(laneY[i])
		w.text(44, y+4, 12, "700", laneColors[i], "", name)
		w.add(`<line x1="130" y1="%.1f" x2="886" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="4 5"/>`, y, y, svgBorder)
	}

	type point struct{ x, y float64 }
	points := make([]point, 0, len(events))
	for i, event := range events {
		_, _, lane := laneForScopeEvent(event, copy)
		x := 150.0 + float64(i)*112.0
		y := float64(laneY[lane])
		points = append(points, point{x: x, y: y})
	}
	for i := 1; i < len(points); i++ {
		w.add(`<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2" opacity="0.68" marker-end="url(#arrow)"/>`, points[i-1].x+18, points[i-1].y, points[i].x-18, points[i].y, svgGray)
	}
	for i, event := range events {
		_, color, _ := laneForScopeEvent(event, copy)
		p := points[i]
		w.add(`<circle cx="%.1f" cy="%.1f" r="18" fill="%s"/>`, p.x, p.y, color)
		w.text(p.x, p.y+5, 12, "700", "#ffffff", "middle", fmt.Sprintf("%d", i+1))
		first, second := splitEventLabel(event)
		w.text(p.x, p.y+35, 12, "700", svgInk, "middle", first)
		if second != "" {
			w.text(p.x, p.y+49, 11, "", svgGray, "middle", second)
		}
	}
	w.text(44, 374, 12, "", svgGray, "", copy.middlewareCaption)

	w.text(28, 424, 15, "700", svgInk, "", copy.edgeCasesTitle)
	renderEdgeCard(&w, 32, 444, "with-next", "before → handler → after", copy.withNextNote, svgGreen)
	renderEdgeCard(&w, 342, 444, "no-next", "before/end → handler", copy.noNextNote, svgOrange)
	renderEdgeCard(&w, 652, 444, "abort-no-return", "before abort → after abort", copy.abortNote, svgRed)
	w.text(28, 656, 11, "", svgGray, "", copy.middlewareSource)
	w.add(`</svg>`)
	return w.b.String()
}

func renderEdgeCard(w *svgWriter, x, y float64, title, sequence, note, color string) {
	w.add(`<rect x="%.1f" y="%.1f" width="276" height="158" rx="12" fill="#ffffff" stroke="%s"/>`, x, y, svgBorder)
	w.text(x+18, y+30, 14, "700", svgInk, "", title)
	w.add(`<rect x="%.1f" y="%.1f" width="52" height="4" rx="2" fill="%s"/>`, x+18, y+40, color)
	w.text(x+18, y+78, 13, "700", color, "", sequence)
	lines := wrapSVGText(note, 32)
	for i, line := range lines {
		w.text(x+18, y+106+float64(i*18), 12, "", svgGray, "", line)
	}
}

func wrapSVGText(value string, limit int) []string {
	words := strings.Fields(value)
	if len(words) == 0 {
		return nil
	}
	lines := []string{words[0]}
	for _, word := range words[1:] {
		last := len(lines) - 1
		if len(lines[last])+1+len(word) <= limit {
			lines[last] += " " + word
		} else {
			lines = append(lines, word)
		}
	}
	return lines
}

func renderMiddlewareFlowMobile(evidence lab.Evidence, copy svgCopy) string {
	width, height := 520, 1090
	var w svgWriter
	subtitle := fmt.Sprintf(copy.generated, evidence.GoVersion, evidence.GinVersion)
	svgHeader(&w, width, height, copy.middlewareTitle, subtitle)
	events := scopeOrderEvents(evidence)
	w.add(`<rect x="16" y="82" width="488" height="458" rx="14" fill="%s" stroke="%s"/>`, svgPanel, svgBorder)
	for i, event := range events {
		y := 122.0 + float64(i)*52.0
		lane, color, _ := laneForScopeEvent(event, copy)
		phase := copy.entered
		if strings.HasSuffix(event, "-after") {
			phase = copy.unwound
		}
		w.add(`<circle cx="40" cy="%.1f" r="16" fill="%s"/>`, y, color)
		w.text(40, y+6, 13, "700", "#ffffff", "middle", fmt.Sprintf("%d", i+1))
		w.add(`<rect x="64" y="%.1f" width="76" height="26" rx="13" fill="%s" opacity="0.12"/>`, y-13, color)
		w.text(102, y+5, 14, "700", color, "middle", lane)
		w.text(150, y+5, 17, "700", svgInk, "", event)
		w.text(496, y+5, 13, "", svgGray, "end", phase)
	}
	for i, line := range wrapSVGText(copy.middlewareCaption, 48) {
		w.text(28, 492+float64(i*18), 13, "", svgGray, "", line)
	}

	w.text(28, 580, 17, "700", svgInk, "", copy.edgeCasesTitle)
	renderMobileEdgeCard(&w, 28, 604, "with-next", "before → handler → after", copy.withNextNote, svgGreen)
	renderMobileEdgeCard(&w, 28, 754, "no-next", "before/end → handler", copy.noNextNote, svgOrange)
	renderMobileEdgeCard(&w, 28, 904, "abort-no-return", "before abort → after abort", copy.abortNote, svgRed)
	w.text(28, 1072, 12, "", svgGray, "", copy.middlewareSource)
	w.add(`</svg>`)
	return w.b.String()
}

func renderMobileEdgeCard(w *svgWriter, x, y float64, title, sequence, note, color string) {
	w.add(`<rect x="%.1f" y="%.1f" width="464" height="136" rx="12" fill="#ffffff" stroke="%s"/>`, x, y, svgBorder)
	w.text(x+20, y+32, 18, "700", svgInk, "", title)
	w.text(x+20, y+66, 16, "700", color, "", sequence)
	for i, line := range wrapSVGText(note, 40) {
		w.text(x+20, y+94+float64(i*19), 15, "", svgGray, "", line)
	}
}

func shutdownTimes(result lab.ShutdownResult) map[string]int64 {
	times := map[string]int64{}
	for _, event := range result.Timeline {
		times[event.Name] = event.ElapsedMS
	}
	return times
}

func shutdownMaxElapsed(result lab.ShutdownResult) int64 {
	var max int64
	for _, event := range result.Timeline {
		if event.ElapsedMS > max {
			max = event.ElapsedMS
		}
	}
	if max < 800 {
		return 800
	}
	return ((max / 100) + 1) * 100
}

func shutdownLaneIndex(event string) int {
	switch {
	case event == "client-started" || strings.HasPrefix(event, "client-status"):
		return 0
	case strings.HasPrefix(event, "handler"):
		return 1
	default:
		return 2
	}
}

func shutdownX(ms int64, left, width float64, scale int64) float64 {
	return left + width*float64(ms)/float64(scale)
}

func renderShutdownTimeline(evidence lab.Evidence, copy svgCopy, mobile bool) string {
	if mobile {
		return renderShutdownTimelineMobile(evidence, copy)
	}
	width, height := 960, 540
	var w svgWriter
	subtitle := fmt.Sprintf(copy.shutdownSubtitle, evidence.Shutdown.HoldMilliseconds)
	svgHeader(&w, width, height, copy.shutdownTitle, subtitle)

	result := evidence.Shutdown
	times := shutdownTimes(result)
	scale := shutdownMaxElapsed(result)
	left, plotWidth := 150.0, 740.0
	laneY := []float64{150, 230, 310}
	laneNames := []string{copy.clientLane, copy.handlerLane, copy.shutdownLane}
	laneColors := []string{svgBlue, svgGreen, svgOrange}

	w.add(`<rect x="24" y="86" width="912" height="292" rx="14" fill="%s" stroke="%s"/>`, svgPanel, svgBorder)
	for i, name := range laneNames {
		y := laneY[i]
		w.text(44, y+5, 13, "700", laneColors[i], "", name)
		w.add(`<line x1="150" y1="%.1f" x2="890" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="4 5"/>`, y, y, svgBorder)
	}
	drawShutdownSpan(&w, times, "client-started", firstPrefixed(times, "client-status"), laneY[0], svgBlue, left, plotWidth, scale)
	drawShutdownSpan(&w, times, "handler-started", "handler-released", laneY[1], svgGreen, left, plotWidth, scale)
	drawShutdownSpan(&w, times, "sigterm-sent", "shutdown-returned", laneY[2], svgOrange, left, plotWidth, scale)

	for tick := int64(0); tick <= scale; tick += 100 {
		x := shutdownX(tick, left, plotWidth, scale)
		w.add(`<line x1="%.1f" y1="344" x2="%.1f" y2="350" stroke="%s"/>`, x, x, svgGray)
		w.text(x, 366, 10, "", svgGray, "middle", fmt.Sprintf("%d ms", tick))
	}
	w.text(520, 118, 14, "700", svgInk, "middle", copy.shutdownCallout)

	for i, event := range result.Timeline {
		lane := shutdownLaneIndex(event.Name)
		x := shutdownX(event.ElapsedMS, left, plotWidth, scale)
		y := laneY[lane]
		color := laneColors[lane]
		w.add(`<circle cx="%.1f" cy="%.1f" r="13" fill="%s" stroke="#ffffff" stroke-width="2"/>`, x, y, color)
		w.text(x, y+4, 10, "700", "#ffffff", "middle", fmt.Sprintf("%d", i+1))
	}

	w.text(36, 410, 13, "700", svgInk, "", copy.shutdownSource)
	for i, event := range result.Timeline {
		column := i / 4
		row := i % 4
		x := 36.0 + float64(column)*455.0
		y := 438.0 + float64(row)*24.0
		label := fmt.Sprintf("%d  %s · "+copy.elapsed, i+1, event.Name, event.ElapsedMS)
		w.text(x, y, 11, "", svgInk, "", label)
	}
	w.add(`</svg>`)
	return w.b.String()
}

func firstPrefixed(times map[string]int64, prefix string) string {
	for name := range times {
		if strings.HasPrefix(name, prefix) {
			return name
		}
	}
	return ""
}

func drawShutdownSpan(w *svgWriter, times map[string]int64, startEvent, endEvent string, y float64, color string, left, width float64, scale int64) {
	start, okStart := times[startEvent]
	end, okEnd := times[endEvent]
	if !okStart || !okEnd || end < start {
		return
	}
	x1 := shutdownX(start, left, width, scale)
	x2 := shutdownX(end, left, width, scale)
	w.add(`<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="9" stroke-linecap="round" opacity="0.20"/>`, x1, y, x2, y, color)
	w.add(`<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2" stroke-linecap="round"/>`, x1, y, x2, y, color)
}

func renderShutdownTimelineMobile(evidence lab.Evidence, copy svgCopy) string {
	width, height := 520, 620
	var w svgWriter
	subtitle := fmt.Sprintf(copy.shutdownSubtitle, evidence.Shutdown.HoldMilliseconds)
	svgHeader(&w, width, height, copy.shutdownTitle, subtitle)
	result := evidence.Shutdown
	times := shutdownTimes(result)
	scale := shutdownMaxElapsed(result)
	left, plotWidth := 110.0, 370.0
	laneY := []float64{142, 204, 266}
	laneNames := []string{copy.clientLane, copy.handlerLane, copy.shutdownLane}
	laneColors := []string{svgBlue, svgGreen, svgOrange}

	w.add(`<rect x="16" y="82" width="488" height="292" rx="14" fill="%s" stroke="%s"/>`, svgPanel, svgBorder)
	for i, name := range laneNames {
		y := laneY[i]
		w.text(24, y+5, 14, "700", laneColors[i], "", name)
		w.add(`<line x1="110" y1="%.1f" x2="480" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="4 5"/>`, y, y, svgBorder)
	}
	drawShutdownSpan(&w, times, "client-started", firstPrefixed(times, "client-status"), laneY[0], svgBlue, left, plotWidth, scale)
	drawShutdownSpan(&w, times, "handler-started", "handler-released", laneY[1], svgGreen, left, plotWidth, scale)
	drawShutdownSpan(&w, times, "sigterm-sent", "shutdown-returned", laneY[2], svgOrange, left, plotWidth, scale)

	for tick := int64(0); tick <= scale; tick += 200 {
		x := shutdownX(tick, left, plotWidth, scale)
		w.text(x, 340, 12, "", svgGray, "middle", fmt.Sprintf("%d", tick))
	}
	w.text(260, 110, 15, "700", svgInk, "middle", copy.shutdownCallout)

	for i, event := range result.Timeline {
		lane := shutdownLaneIndex(event.Name)
		x := shutdownX(event.ElapsedMS, left, plotWidth, scale)
		y := laneY[lane]
		color := laneColors[lane]
		w.add(`<circle cx="%.1f" cy="%.1f" r="15" fill="%s" stroke="#ffffff" stroke-width="2"/>`, x, y, color)
		w.text(x, y+5, 13, "700", "#ffffff", "middle", fmt.Sprintf("%d", i+1))
	}

	w.text(28, 404, 15, "700", svgInk, "", copy.shutdownSource)
	for i, event := range result.Timeline {
		y := 432.0 + float64(i)*26.0
		label := fmt.Sprintf("%d  %s · "+copy.elapsed, i+1, event.Name, event.ElapsedMS)
		w.text(32, y, 16, "", svgInk, "", label)
	}
	w.add(`</svg>`)
	return w.b.String()
}
