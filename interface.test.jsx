// @vitest-environment jsdom
import {test,expect,vi} from 'vitest'
import {screen as s,waitFor,fireEvent} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
test('React controls with a running local FastAPI instance',async()=>{
 const client=globalThis.fetch
 globalThis.fetch=(url,opt)=>client(new URL(url,'http://127.0.0.1:3000'),opt)
 document.body.innerHTML='<div id="root"></div>'
 window.scrollTo=()=>{}
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 HTMLDialogElement.prototype.close=function(){this.open=false}
 URL.createObjectURL=vi.fn(()=> 'blob:test')
 URL.revokeObjectURL=vi.fn()
 HTMLAnchorElement.prototype.click=vi.fn()
 const u=userEvent.setup()
 await import('./src/main.jsx')
 await s.findByText('Model online',{}, {timeout:7000})
 const click=async name=>u.click(s.getByRole('button',{name,exact:true}))
 const fill=(name,value)=>fireEvent.change(s.getByLabelText(name),{target:{value}})
 await click('Menu');await click('Menu')
 await click('Dark mode');expect(document.documentElement.classList.contains('dark')).toBeTruthy()
 await click('Light mode')
 await click('Scan URL');s.getByRole('alert')
 fill('URL to scan','example.org');await click('Clear input')
 await u.click(s.getByRole('switch'))
 await click('Check expected domain');fill('Expected domain','google.com')
 fill('URL to scan','https://google.com/');await click('Scan URL')
 await s.findByText(/saved Tranco/)
 await click('Export JSON');expect(URL.createObjectURL).toHaveBeenCalled()
 await click('Close');await click('Check expected domain')
 await click('Bulk scan');fill('URLs to scan','https://amazon.com/\nbad\nhttps://google.com/?secret=test')
 await click('Scan URLs');await s.findByText('Batch results (3)')
 expect(localStorage.getItem('pl-history')).not.toContain('secret=test')
 await click('Export');await click('Dismiss batch')
 await click('Page scan')
 expect(s.getByRole('button',{name:'Live website'}).disabled).toBe(true)
 await click('Saved HTML')
 await u.click(s.getByLabelText('Compare with earlier HTML')); s.getByLabelText('Earlier HTML'); await u.click(s.getByLabelText('Compare with earlier HTML'))
 for(const label of ['Simple page','Misleading link','Off-site form','Compare changes']){
   await click(label); await click('Scan page')
   await s.findByText('URL + HTML report',{}, {timeout:10000})
   await click('HTML outline'); await click('Page preview')
   if(label==='Compare changes')expect(document.body.textContent).toContain('Earlier → current')
   await click('Close')
 }
 const nav=async (name,heading)=>{
  await u.click(s.getByRole('link',{name,exact:true}))
  await s.findByText(heading)
 }
 await nav('History','Scan history')
 fill('Search URLs','google.com');fill('Search URLs','')
 await u.selectOptions(s.getByLabelText('Filter verdicts'),'Invalid')
 await u.selectOptions(s.getByLabelText('Filter verdicts'),'Review');await u.selectOptions(s.getByLabelText('Filter verdicts'),'All verdicts')
 await click('Clear');await click('Cancel');await click('Clear');await click('Clear history')
 await s.findByText('No scans yet')
 await nav('Model Insights','Homepage experiment · 2.2')
 await u.click(s.getByText('Compare the original and screening scores'));s.getByText('0.84384')
 await u.click(s.getByText('Check all 55 features'));expect(s.getAllByText(/0 mismatches/)).toHaveLength(55)
 await nav('Project Review','Print review')
 await nav('URL Scanner','Phishing URL Scanner')
},40000)
