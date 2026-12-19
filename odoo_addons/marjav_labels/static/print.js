/* NIIMBOT is vendored under MIT; see vendor/README.md. No background printing. */
(() => {
    'use strict';
    const root = document.getElementById('marjav-print');
    if (!root) return;
    const base = `/marjav/labels/${root.dataset.job}`;
    const button = document.getElementById('print');
    const status = document.getElementById('print-status');
    let job = null;
    let busy = false;
    let bridge = null;
    const localConnect = document.getElementById('local-connect');
    const localPrint = document.getElementById('local-print');
    const localDisconnect = document.getElementById('local-disconnect');
    const localStatus = document.getElementById('local-status');
    function updateLocal() {
        if (!localConnect) return;
        localConnect.disabled = busy || !bridge || !document.getElementById('local-device').value;
        localDisconnect.disabled = busy || !bridge?.connected;
        localPrint.disabled = busy || !bridge?.connected || job?.state !== 'ready';
    }
    async function localPost(path, values = {}) {
        const options={method:'POST',credentials:'same-origin'};
        if(bridge.mode==='odoo-relay'){
            options.body=new URLSearchParams({csrf_token:document.getElementById('csrf').value,...values});
        }else{
            options.headers={'Content-Type':'application/json','X-Marjav-Local-Token':bridge.token};
            options.body=JSON.stringify(values);
        }
        const response = await fetch('/marjav-local/' + path, options);
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'El conector local no confirmó la operación.');
        return result;
    }
    async function loadBridge() {
        if (!localConnect) return;
        try {
            const response = await fetch('/marjav-local/status', {cache:'no-store',credentials:'same-origin'});
            if (!response.ok || !(response.headers.get('content-type') || '').includes('application/json')) return;
            const result = await response.json();
            if (!result.bridge) {
                localStatus.textContent=result.error || 'La PC de impresión no está conectada al servicio.';
                return;
            }
            bridge = result;
            const select = document.getElementById('local-device');
            for (const device of bridge.devices) {
                const option = document.createElement('option');option.value=device.address;option.textContent=device.name;
                select.append(option);
            }
            document.getElementById('local-help').textContent = bridge.mode==='odoo-relay' ?
                'La PC de impresión está enlazada con Odoo del celular. Podés conectar e imprimir desde esta dirección.' :
                'Conector Python disponible. Primero conectá la B1 y después elegí imprimir.';
            localStatus.textContent = bridge.connected ? 'B1 conectada por RFCOMM.' :
                bridge.devices.length ? 'B1 registrada. Encendela y cerrá otras apps que la estén usando.' : 'Registrá la B1 en los ajustes Bluetooth de Linux y recargá esta pantalla.';
            updateLocal();
        } catch (_) { localStatus.textContent = 'No se pudo consultar la PC de impresión. Comprobá que esté encendida y recargá esta pantalla.'; }
    }
    const model = {name_prefixes: ['B1'], task: 'b1', density: 3, label_type: 1, speed: 1};
    async function post(path, values = {}) {
        const body = new URLSearchParams({csrf_token: document.getElementById('csrf').value, ...values});
        const response = await fetch(base + path, {method: 'POST', body, credentials: 'same-origin'});
        if (!response.ok || !(response.headers.get('content-type') || '').includes('application/json')) {
            throw new Error('Odoo no confirmó la operación. Actualizá esta pantalla para comprobar el estado.');
        }
        return response.json();
    }
    async function load() {
        const response = await fetch(base + '/data', {cache: 'no-store', credentials: 'same-origin'});
        if (!response.ok || !(response.headers.get('content-type') || '').includes('application/json')) {
            throw new Error('Iniciá sesión en Odoo para consultar las etiquetas.');
        }
        job = await response.json();
        updateLocal();
        document.getElementById('job-summary').textContent = `${job.label_count} etiquetas · ${job.row_count} filas · estado: ${job.state}`;
        button.disabled = job.state !== 'ready' || !window.isSecureContext || !navigator.bluetooth;
        if (job.state !== 'ready') status.textContent = 'Este trabajo ya se inició. Revisá su resultado en Odoo antes de reimprimir.';
        else if (!window.isSecureContext || !navigator.bluetooth) status.textContent = 'Podés descargar los PNG. Para Bluetooth, abrí esta pantalla desde localhost/HTTPS en un navegador compatible.';
        const preview = document.getElementById('preview');
        for (let i = 0; i < Math.min(job.row_count, 10); i++) {
            const figure = document.createElement('figure');
            const image = document.createElement('img');
            image.src = `${base}/row/${i}.png`;
            image.alt = `Fila ${i + 1}`;
            image.style.cssText = 'width:384px;max-width:100%;border:1px solid #aaa;image-rendering:pixelated';
            const caption = document.createElement('figcaption');
            caption.textContent = `Fila ${i + 1}`;
            figure.append(image, caption); preview.append(figure);
        }
        if (job.row_count > 10) document.getElementById('more-rows').textContent = 'Vista previa de las primeras 10 filas. La impresión y el ZIP incluyen todas.';
    }
    button.addEventListener('click', async () => {
        if (busy || !job || job.state !== 'ready') return;
        busy = true; button.disabled = true; updateLocal();
        let token = null;
        try {
            status.textContent = 'Seleccioná tu NIIMBOT B1…';
            // First awaited operation: preserve the user gesture for the chooser.
            const printer = await Niimbot.identify(model);
            if (!printer || printer.modelId !== 4096) throw new Error('Este perfil requiere NIIMBOT B1 (203 dpi). No se envió el trabajo.');
            const begun = await post('/begin'); token = begun.token; job.state = 'sending';
            const urls = Array.from({length: job.row_count}, (_, i) => `${base}/row/${i}.png`);
            await Niimbot.printBatch(urls, {model, size: {w_px: 384, h_px: 160, offset_y_px: 0},
                onProgress: message => { status.textContent = `Imprimiendo: ${message}`; }});
            const result = await post('/finish', {token, result: 'sent'});
            job.state = result.state;
            status.textContent = 'La impresora confirmó el envío. Comprobá la alineación y la lectura de los códigos.';
        } catch (error) {
            if (token) {
                try { const result = await post('/finish', {token, result: 'unknown'}); job.state = result.state; }
                catch (_) { job.state = 'unknown'; }
                status.textContent = 'Resultado incierto: comprobá el papel. No se reenvió el trabajo. ' + error.message;
            } else {
                status.textContent = error.message + ' Si Odoo llegó a iniciar el envío, comprobá su estado antes de volver a imprimir.';
            }
        } finally {
            busy = false; updateLocal();
            // A successful /begin might have lost its response. Reload before any retry.
            button.disabled = true;
        }
    });
    localConnect?.addEventListener('click', async () => {
        if (busy || !bridge) return;
        busy=true;updateLocal();
        localStatus.textContent='Abriendo el canal serie de la B1; no se imprime…';
        try {
            const result=await localPost('connect',{address:document.getElementById('local-device').value});
            bridge.connected=result.connected;
            localStatus.textContent='NIIMBOT B1 identificada y conectada por Python. Podés imprimir cuando lo decidas.';
        } catch (error) { bridge.connected=false;localStatus.textContent=error.message; }
        finally {busy=false;updateLocal();}
    });
    localDisconnect?.addEventListener('click',async()=>{
        if(busy || !bridge)return;
        busy=true;updateLocal();
        try {await localPost('disconnect');bridge.connected=false;localStatus.textContent='B1 desconectada.';}
        catch(error){localStatus.textContent=error.message;}
        finally{busy=false;updateLocal();}
    });
    localPrint?.addEventListener('click',async()=>{
        if(busy || !bridge?.connected || job?.state!=='ready')return;
        busy=true;updateLocal();button.disabled=true;
        let token=null;
        try{
            const begun=await post('/begin');token=begun.token;job.state='sending';
            localStatus.textContent=`Imprimiendo ${job.row_count} filas con Python. Esperá la confirmación y no cierres esta pantalla.`;
            let result=await localPost('print',{job_id:job.id});
            if(result.queued){
                const deadline=Date.now()+8*60*60*1000;
                while(!result.confirmed){
                    if(result.state==='unknown')throw new Error(result.error || 'La PC no confirmó el envío.');
                    if(Date.now()>deadline)throw new Error('El envío quedó sin confirmar. Revisá su estado antes de reimprimir.');
                    await new Promise(resolve=>setTimeout(resolve,2000));
                    result=await localPost('progress',{job_id:job.id});
                    localStatus.textContent=`Impresión en la PC: ${result.completed_rows || 0} de ${job.row_count} filas confirmadas.`;
                }
            }
            if(!result.confirmed || result.rows!==job.row_count)throw new Error('La impresora no confirmó todas las filas.');
            const finished=await post('/finish',{token,result:'sent'});job.state=finished.state;
            localStatus.textContent='La B1 confirmó todas las filas. Comprobá alineación y lectura de los códigos.';
        }catch(error){
            if(token){try{await post('/finish',{token,result:'unknown'});}catch(_){} }
            job.state='unknown';
            localStatus.textContent='Comprobá el papel y el estado en Odoo antes de reimprimir. No se reenvió el trabajo. '+error.message;
        }finally{busy=false;updateLocal();localPrint.disabled=true;}
    });
    window.addEventListener('beforeunload', event => {
        if (busy) { event.preventDefault(); event.returnValue = ''; }
    });
    load().catch(error => { status.textContent = error.message; button.disabled = true; });
    loadBridge();
})();
