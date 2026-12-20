// Optional offline interaction test. Only run on a trusted, freshly built guide.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");

async function test() {
  const browser = await chromium.launch({channel: process.env.GUIDE_BROWSER || "chrome", headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1320,height:960},offline:true});
    const errors = [];
    page.on("pageerror", error => errors.push(String(error)));
    await page.route(/^https?:/, route => route.abort());
    await page.goto(pathToFileURL(process.argv[2]).href);
    page.setDefaultTimeout(4000);
    const home = page.locator('main > .tabs > [role=tablist] button');
    assert.equal(await home.count(),4);
    await home.first().focus();
    await page.keyboard.press("ArrowRight");
    assert.equal(await home.nth(1).getAttribute("aria-selected"),"true");
    await home.first().click();
    for (const width of [1320,390,320]) {
      await page.setViewportSize({width,height:850});
      const result = await page.evaluate(async () => {
        let topics=0, sights=0, tabs=0, folds=0, checks=0, images=0, maps=0;
        const expect = (ok, message) => { if (!ok) throw new Error(message); };
        const visible = el => !!el.getClientRects().length;
        function color(el, expected) {
          expect(el && getComputedStyle(el).color==='rgb('+expected+')', 'Text color '+el?.textContent.slice(0,24));
        }
        const dark='46, 50, 47', teal='25, 115, 94', blue='30, 103, 163', orange='175, 82, 24';
        function sight(grid) {
          const [photo, copy] = sights++%2 ? [...grid.children].reverse() : grid.children;
          expect(grid.children.length===2 && photo.firstElementChild.matches('figure') &&
                 !photo.querySelector('h3,p,.grid') && !copy.querySelector('figure,.grid') &&
                 copy.children.length===6,'One place per pair');
          if (innerWidth>760) {
            const a=photo.getBoundingClientRect(), b=copy.getBoundingClientRect();
            expect(Math.abs(a.top-b.top)<2 && Math.abs(a.width/(a.width+b.width)-.58)<.01,'Desktop columns');
          }
          const [title,when,body,tip,story,access]=copy.children;
          expect(title.matches('h3') && story.matches('details') && access.matches('details'),'Copy structure');
          color(title,dark); color(title.firstElementChild,teal);
          color(when.firstElementChild,/主线|顺路/.test(when.textContent.slice(0,2)) ? teal : orange);
          color(when.lastElementChild,'98, 105, 99');
          color(body,dark); color(tip,dark); color(tip.firstElementChild,teal);
          color(story.querySelector('summary .blue'),blue); color(access.querySelector('summary'),dark);
        }
        color(document.querySelector('main>p'), teal);
        const route = document.querySelector('main > .tabs > [role=tabpanel]');
        const heads = [...route.querySelectorAll(':scope > h2')].map(e => e.textContent);
        const both = heads[1] === '02　沿途海拔与驾驶强度';
        const full = both || heads[1] === '02　沿途海拔';
        const movement = both || ['02　每日移动强度','02　每日驾驶强度'].includes(heads[1]);
        const offset = Number(full || movement);
        const overview = heads[1+offset].endsWith('每日行程');
        expect(heads.length === 3+offset+Number(overview) && heads.at(-1).endsWith('每日时间表') &&
               heads.every((s,i) => s.startsWith(String(i+1).padStart(2,'0')+'　')), 'Route sections');
        expect(route.querySelectorAll(':scope > figure').length===1+offset+Number(both), 'Optional chart');
        const days = [...route.querySelectorAll(':scope > details')].filter(d=>d.querySelector('summary h3'));
        const dailyHeights = days.filter(d=>d.querySelector('table th:nth-child(3)')?.textContent==='当日最高点');
        const altTable = [...route.querySelectorAll(':scope > .scroll > table')].find(
          t=>t.rows[0].cells[1]?.textContent==='当日最高点');
        const summaries = [...route.querySelectorAll(':scope > .scroll > table')].filter(t=>t!==altTable);
        expect(summaries.length===Number(overview) && (!overview ||
          (summaries[0].rows.length===days.length+1 && [3,4].includes(summaries[0].rows[0].cells.length))), 'Overview');
        expect(!altTable || full,'Altitude table scope');
        if (full && !altTable) {
          expect(dailyHeights.length===days.length, 'Elevation values retained');
        } else if (full) {
          expect(altTable.rows.length===days.length+1 && dailyHeights.length===days.length, 'Dual heights');
          days.forEach((d,i)=>{
            const [date,peak,high,stay,night]=[...altTable.rows[i+1].cells].map(c=>c.textContent);
            const metrics=d.querySelector('table').rows[1].cells;
            expect(date===d.querySelector('time').textContent && metrics[2].textContent===peak+' · '+high &&
              metrics[3].textContent===(night==='—'?stay:stay+' · '+night), 'DAY vs elevation');
          });
        } else for (const d of dailyHeights) {
          expect(d.querySelector(':scope > .scroll + p > strong'), 'Local activity note');
        }
        function fits() {
          expect(document.documentElement.scrollWidth<=innerWidth, "Page overflow");
        }
        async function visit(parent) {
          for (const child of parent.children) {
            if (child.matches(".tabs")) {
              const buttons = [...child.firstElementChild.children];
              const panels = [...child.children].slice(1);
              expect(buttons.length && buttons.length===panels.length && visible(panels[0]),"Default tab");
              for (const [i,button] of buttons.entries()) {
                button.click();
                expect(button.getAttribute("aria-selected")==="true" &&
                  button.getAttribute("aria-controls")===panels[i].id && visible(panels[i]) &&
                  panels.filter(visible).length===1, "Panel switch");
                tabs++;
                await visit(panels[i]);
              }
              buttons[0].click();
            } else if (child.matches("details")) {
              const summary = child.querySelector("summary");
              const backup = child.matches(".map-backup");
              if (backup) {
                expect(child.open && !visible(child.previousElementSibling.previousElementSibling),"Offline fallback");
                summary.click();
              }
              expect(!child.open && visible(summary),"Initial fold");
              const topic = summary.querySelector('.blue');
              if (topic) {
                const box = summary.getBoundingClientRect();
                const lines = Array.from(topic.getClientRects());
                expect(topic.textContent.trim() && lines.length &&
                  lines.every(r => r.width > 0 && r.height > 0 && r.left >= -1 &&
                    r.right <= innerWidth+1 && r.top >= box.top-1 && r.bottom <= box.bottom+1) &&
                  summary.scrollWidth <= summary.clientWidth+1 &&
                  summary.scrollHeight <= summary.clientHeight+1,
                  "Clipped or missing topic "+topic.textContent.slice(0,36));
                color(topic,blue);
                topics++;
              }
              summary.click();
              expect(child.open && visible(child.lastElementChild),"Expand");
              if (topic) {
                for (const [i,p] of [...child.children].slice(1).entries()) {
                  color(i%2 ? p : p.firstElementChild,i%2 ? dark : blue);
                  if (i%2) for (const item of p.querySelectorAll('*')) color(item,dark);
                }
              }
              await visit(child);
              summary.click();
              expect(!child.open,"Collapse");
              if (backup) summary.click();
              folds++;
            } else if (child.matches('input[type="checkbox"]')) {
              const initial = child.checked;
              child.click();
              expect(initial!==child.checked, "Check");
              child.click();
              expect(initial===child.checked, "Restore");
              checks++;
            } else if (child.matches("img")) {
              expect(child.src.startsWith("data:image/"),"External image");
              await child.decode();
              expect(child.naturalWidth && visible(child),"Image decode");
              images++;
            } else if (child.matches("iframe")) {
              expect(child.src===child.parentElement.nextElementSibling.querySelector("a").href,"Route link");
              maps++;
            } else {
              if (child.matches('.grid') && child.querySelector('figure')) sight(child);
              if (child.matches(".grid") && innerWidth<=760)
                expect(child.children[1].offsetTop>child.children[0].offsetTop,"Mobile columns");
              await visit(child);
            }
          }
          fits();
        }
        await visit(document.body);
        expect(tabs>=5 && folds && checks && sights,"Missing controls");
        expect(topics===sights+1, "Check one collapsed title per sight plus the route introduction");
        return {width:innerWidth,topics,sights,tabs,folds,checks,images,maps,full,movement,altitudeDays:dailyHeights.length};
      });
      console.log(JSON.stringify(result));
    }
    // Exercise connectivity changes while all external requests remain intercepted.
    if (await page.locator("details.map-backup").count()) {
      for (const offline of [false,true]) {
        await page.context().setOffline(offline);
        await page.waitForFunction(state => navigator.onLine!==state &&
          [...document.querySelectorAll("details.map-backup")].every(shot =>
            shot.open===state && shot.previousElementSibling.previousElementSibling.hidden===state),offline);
      }
    }
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close();
  }
}
test().catch(error=>{console.error(error);process.exitCode=1;});
