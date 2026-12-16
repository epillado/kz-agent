    it('auditoría: turna aunque las prevenciones no se pudieron leer', async () => {
        const srv = servidor()
        const leerPrevenciones = vi.fn(async () => { throw new TypeError('Failed to fetch') })
        const orden: string[] = []
        const ejecutar = vi.fn(async () => { orden.push('turnar'); return ok(turnada) })
        const e = puertoFalso({
            detalle: vi.fn(async () => ok(completo())),
            prevenciones: leerPrevenciones,
            destinatarios: vi.fn(async () => ok([ANA])),
            ejecutar,
        })
        const finalizar = vi.fn(async () => {
            orden.push('finalizar')
            return ok({ estado: 'SIN_PREVENCION' })
        })
        const d = dictamenFalso({
            ...srv.puerto,
            finalizar,
            guardarAgrupaciones: vi.fn(async () => { orden.push('guardar grupos'); return ok(agrupaciones()) }),
        })
        montar(e, d, 'DICTAMINADOR', '/expedientes/t1/dictamen?turnar=1')
        const resumen = await screen.findByRole('dialog', { name: 'Resumen de dictaminación · HM-2026-000001' })
        await within(resumen).findByRole('region', { name: 'Configuración de autorizaciones' })
        await waitFor(() => expect(leerPrevenciones).toHaveBeenCalledTimes(1))
        expect(within(resumen).queryByRole('button', { name: 'Reintentar' })).toBeNull()
        sector(resumen, 'Silla de madera', '337')
        sector(resumen, 'Mesa de madera', '337')
        elegirAprobador(resumen)
        expect(boton(resumen, 'Turnar a Aprobador').disabled).toBe(false)
        fireEvent.click(boton(resumen, 'Turnar a Aprobador'))
        await waitFor(() => expect(ejecutar).toHaveBeenCalledWith('t1', { accion: 'TURNAR_APROBADOR', destinatarioId: 'ap1' }))
        expect(orden).toEqual(['finalizar', 'guardar grupos', 'turnar'])
    })
