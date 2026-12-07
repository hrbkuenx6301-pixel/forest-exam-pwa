from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page()
    page.goto("http://127.0.0.1:8765/index.html")
    result=page.evaluate("""()=>{let count=0;for(const {spec} of csTrainingSpecs){for(let i=0;i<100;i++){const {values,ans}=csTrainingValues(spec);if(!Number.isFinite(ans)||Math.abs(spec.run(values)-ans)>1e-7*Math.max(1,Math.abs(ans)))throw Error(spec.title);const rounded=Number(ans.toFixed(4));const opts=csTrainingOptions(rounded,4);if(opts.length!==4||new Set(opts).size!==4||!opts.includes(rounded))throw Error('options '+spec.title);count++}}return count}""")
    assert result==2800,result
    print("PASS",result,"generated problems; same-model consistency, not independent formula verification")
    b.close()
