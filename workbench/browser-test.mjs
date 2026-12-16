// Run with the local production server. Only the browser UI and real file downloads are used.
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import { tab, sleep } from '../core/browser.mjs'
import { unzipSync, strFromU8 } from 'fflate'
const out = path.resolve('build/m3')
fs.mkdirSync(out, { recursive: true })
const source = path.resolve('examples/cerberus/reference/s11')
const input = ['json', 'atlas', 'png'].map((ext) => path.join(source, 'cerberus.' + ext))
const original = input.map((f) => fs.readFileSync(f))
const log = []
await tab(async ({ send, run, messages }) => {
  const until = async (expr) => {
    for (let n = 0; n < 180; n++) {
      if (await run('!!document.querySelector(".error")'))
        throw Error(await run('document.querySelector(".error").textContent'))
      if (await run(expr)) return
      await sleep(100)
    }
    throw Error('Timed out ' + expr)
  }
  const shot = async (name) => {
    await sleep(250)
    fs.writeFileSync(
      path.join(out, name + '.png'),
      Buffer.from((await send('Page.captureScreenshot')).data, 'base64'),
    )
  }
  const ready = async () => {
    await sleep(100)
    await until('!!document.querySelector("#apply:not(:disabled)") && !!document.querySelector("tbody")')
  }
  const click = (id) => run('document.querySelector("#' + id + '").click()')
  const select = (id, value, event = 'change') =>
    run(
      "(()=>{let el=document.querySelector('#" +
        id +
        "');el.value=" +
        JSON.stringify(value) +
        ";el.dispatchEvent(new Event('" +
        event +
        "',{bubbles:true}))})()",
    )
  const time = () => run('Number(document.querySelector("#timeline").value)')
  const downloads = fs.mkdtempSync(path.join(out, 'downloads-'))
  const download = async (label) => {
    await click('export')
    const file = path.join(downloads, 'cerberus-export.zip')
    for (let i = 0; i < 80 && !fs.existsSync(file); i++) await sleep(100)
    const zip = fs.readFileSync(file)
    const files = unzipSync(zip)
    assert.ok(files['cerberus.json'] && files['cerberus.png'] && files['cerberus.atlas'])
    fs.renameSync(file, path.join(downloads, label + '.zip'))
    fs.writeFileSync(path.join(out, label + '.zip'), zip)
    log.push([
      label,
      await run('document.querySelector("tbody tr:last-child").innerText'),
      Object.keys(files),
    ])
    return files
  }
  await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: downloads })
  await send('Emulation.setDeviceMetricsOverride', {
    width: 1440,
    height: 900,
    deviceScaleFactor: 1,
    mobile: false,
  })
  try {
    await send('Page.navigate', { url: 'http://127.0.0.1:8765/' })
    await ready()
    await click('sample')
    await ready()
    await shot('workbench')
    await download('compact')
    const { root } = await send('DOM.getDocument')
    const { nodeId } = await send('DOM.querySelector', { nodeId: root.nodeId, selector: '#files' })
    await send('DOM.setFileInputFiles', { nodeId, files: input })
    await ready()
    await select('preset', '50% Asset')
    await click('apply')
    await ready()
    await shot('resize')
    await download('resize')
    await click('equal')
    await shot('equal')
    await click('actual')
    await click('resize')
    await click('apply')
    await ready()
    const raw = await download('original')
    for (let i = 0; i < input.length; i++)
      assert.deepEqual(Buffer.from(raw[path.basename(input[i])]), original[i])
    const clips = await run('Array.from(document.querySelector("#clip").options,o=>o.value)')
    assert.equal(clips.length, 9)
    for (const name of clips) {
      await select('clip', name)
      await sleep(270)
      await click('play')
      const t = await time()
      assert.ok(t > 0, name)
      await sleep(90)
      assert.equal(await time(), t)
      log.push([name, t])
    }
    await select('clip', 'attack_breath')
    const rect = await run("document.getElementById('timeline').getBoundingClientRect().toJSON()")
    const mouse = (type, f) => send('Input.dispatchMouseEvent', {
      type, x: rect.x + rect.width * f, y: rect.y + rect.height/2, button:'left',
      clickCount: 1, buttons: type==='mouseReleased'?0:1
    })
    await mouse('mousePressed',.12)
    await mouse('mouseMoved',.4)
    await mouse('mouseReleased',.4)
    await sleep(120)
    const dragged=await time()
    assert.ok(Math.abs(dragged-1)<.04)
    log.push(['timeline drag',dragged])
    await select('timeline', 1, 'input')
    await click('next')
    assert.ok(Math.abs((await time()) - 1 - 1 / 30) < 0.0001)
    await click('prev')
    assert.equal(await time(), 1)
    await shot('sync')
    await click('loop')
    await select('speed', '2')
    await select('timeline', 2.43, 'input')
    await click('play')
    await sleep(400)
    assert.equal(await time(), 2.5)
    await click('restart')
    await sleep(175)
    assert.ok((await time()) < 1.5)
    await select('timeline', 1, 'input')
    await click('resize')
    await click('pixel')
    await click('apply')
    await ready()
    assert.equal(await time(), 1)
    await shot('combined')
    await click('atlas')
    await shot('atlas')
    await click('atlas')
    await select('block', 8, 'input')
    await run("document.querySelector('.export button+button').click()")
    await run("document.querySelector('.popover input').click()")
    const files = await download('combined')
    assert.equal(JSON.parse(strFromU8(files['recipe.json'])).block, 4)
    assert.equal(JSON.parse(strFromU8(files['stats.json'])).paletteSize, 32)
    await run(
      "document.body.insertAdjacentHTML('beforeend','<input hidden type=file multiple id=dropSource>')",
    )
    const drop = await send('DOM.querySelector', { nodeId: root.nodeId, selector: '#dropSource' })
    await send('DOM.setFileInputFiles', { nodeId: drop.nodeId, files: input })
    await run(
      "(()=>{const d=new DataTransfer();for(const f of document.querySelector('#dropSource').files)d.items.add(f);document.querySelector('main').dispatchEvent(new DragEvent('drop',{bubbles:true,dataTransfer:d}))})()",
    )
    await ready()
    assert.ok(await run("document.querySelector('.caption small').textContent.includes('8 px')"))
    log.push('file drop + changed block applied')
    for (let i = 0; i < input.length; i++) assert.deepEqual(fs.readFileSync(input[i]), original[i])
    assert.equal(messages.filter((m) => /^(exception|error)/.test(m)).length, 0)
    fs.writeFileSync(path.join(out, 'browser.json'), JSON.stringify(log, null, 2))
    console.log(log)
  } finally {
    console.log(
      messages
        .filter((m) => /^(exception|error)/.test(m))
        .slice(-5)
        .map((m) => m.slice(0, 600)),
    )
    await shot('last')
  }
})
