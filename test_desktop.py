import unittest,time,tempfile
from unittest.mock import patch
from pathlib import Path
import desktop as d

class DebateTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in [patch.object(d.vault,'memory',return_value=('','Off')),patch.object(d,'BASE',Path(tmp.name)),patch.object(d.vault,'read',return_value=({},set())),patch.object(d,'respond',side_effect=self.reply)]:
            mock.start()
            self.addCleanup(mock.stop)
        self.root=d.tk.Tk()
        self.root.withdraw()
        self.a=d.Squad(self.root)
        self.addCleanup(self.root.destroy)
        self.addCleanup(lambda:self.root.after_cancel(self.a.timer))
        self.a.cloud={'Gemini','Groq'}
        self.calls=[]
        self.fail=set()

    def reply(self,router,name,prompt,system,choices=None):
        stage=self.a.stage if self.a.debating else 0
        self.calls.append((stage,name,prompt))
        if (stage,name) in self.fail: raise OSError('test unavailable')
        if (stage,name)==getattr(self,'blocked',None): raise d.providers.Blocked()
        if stage==2 and name=='Qwen':
            if 'Proposal by Gemini' in prompt:
                return 'model','answer-2-Qwen check the empty input to rule out invalid access.'
            return 'model','answer-2-Qwen try a missing target between two adjacent values.'
        if stage==4:
            peer='Gemini' if name!='Gemini' else 'Qwen'
            return 'model',f'VOTE: {peer}\nanswer-4-{name}'
        return 'model',f'answer-{stage}-{name}'

    def run_chat(self,mode='Debate'):
        self.a.select(mode)
        self.a.input.insert('end','Sample question')
        self.a.send()
        until=time.monotonic()+5
        while self.a.busy and time.monotonic()<until:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.a.busy)
        return [m for m in self.a.messages if m[0]=='Final answer']

    def test_exchange(self):
        self.assertEqual(len(self.run_chat()),1)
        self.assertEqual(len(self.calls),14)
        for stage,name,prompt in self.calls:
            if stage==2 and name=='Qwen':
                self.assertEqual(sum('answer-1-'+peer in prompt for peer in ('Gemini','Groq')),1)
                continue
            for earlier in range(1,stage):
                for who in self.a.targets():
                    self.assertIn(f'answer-{earlier}-{who}',prompt)
        self.a.new()
        self.a.history.selection_set(0)
        self.a.load(None)
        self.assertEqual(self.a.messages[-1][0],'Final answer')

    def test_three_rounds(self):
        self.a.rounds.set(3)
        self.assertEqual(len(self.run_chat()),1)
        self.assertEqual(len(self.a.exchanges),3)
        self.assertEqual(sum(stage==3 for stage,_,_ in self.calls),9)
        self.assertIn("Gemini 2",self.a.tally)
        for stage,_,prompt in self.calls:
            if stage==4:
                self.assertIn("Rebuttal 3",prompt)
                self.assertNotIn("answer-4-",prompt)
            if stage==5:
                self.assertIn(self.a.tally,prompt)

    def test_invalid_and_tied(self):
        a=self.a
        a.openings=dict.fromkeys(["Qwen","Groq","Gemini"])
        a.ballots={}
        for text in ("VOTE: Qwen","VOTE: Groq or Gemini","Unknown"):
            a.record_vote("Qwen",text)
        self.assertFalse(a.ballots)
        self.assertIn("No valid",a.count_votes())
        a.record_vote("Groq","VOTE: Qwen")
        a.record_vote("Qwen","VOTE: Groq")
        a.record_vote("Gemini","ABSTAIN")
        self.assertIn("Tie",a.count_votes())
        self.assertIn("2/3",a.count_votes())

    def test_vote_failure(self):
        self.fail={(4,n) for n in ("Gemini","Groq","Qwen")}
        self.assertEqual(len(self.run_chat()),1)
        self.assertIn("No valid",self.a.tally)

    def test_four_way(self):
        self.a.router.kaggle=object()
        self.assertEqual(len(self.run_chat()),1)
        self.assertIn("Kaggle",self.a.ballots)
        self.assertEqual([i for i,n,_ in self.calls if n=="Kaggle"],[1,2,3,4])
        self.a.record_vote("Qwen","VOTE: Kaggle")
        self.assertEqual(self.a.ballots["Qwen"][0],"Kaggle")
        self.assertIn("Kaggle 1",self.a.count_votes())

    def test_kaggle_loss_in_chat(self):
        self.a.router.kaggle=object()
        self.fail={(0,'Kaggle')}
        self.run_chat('Kaggle')
        self.assertEqual([n for _,n,_ in self.calls],['Kaggle','Qwen'])
        self.assertEqual(self.a.messages[-1][0],'Qwen')
        self.assertIn('Kaggle',self.a.offline)
        self.calls.clear()
        self.run_chat('Kaggle')
        self.assertEqual([n for _,n,_ in self.calls],['Qwen'])

    def test_rejoin(self):
        a=self.a
        a.router.kaggle=object()
        for state in ['Expired','Connected']:
            a.checks.put((a.health_epoch,'Kaggle',state))
            a.monitor()
            self.assertEqual('Kaggle' in a.targets(),state=='Connected')

    def test_kaggle_midround(self):
        self.a.router.kaggle=object()
        self.a.rounds.set(3)
        self.fail={(3,'Kaggle')}
        self.assertEqual(len(self.run_chat()),1)
        self.assertEqual([i for i,n,_ in self.calls if n=='Kaggle'],[1,2,3])
        self.assertEqual(len(self.a.ballots),3)

    def test_only_local_left(self):
        self.a.router.kaggle=object()
        self.a.cloud.clear()
        self.fail={(2,'Kaggle')}
        self.assertEqual(len(self.run_chat()),1)
        self.assertEqual(self.a.messages[-1][-1],'answer-5-Qwen')
        self.assertFalse(self.a.ballots)

    def test_direct_refusal_no_fallback(self):
        self.blocked=(0,'Groq')
        self.run_chat('Groq')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.a.messages[-1][0],'Notice')

    def test_everyone_no_duplicate(self):
        self.a.router.kaggle=object()
        self.fail={(0,'Kaggle')}
        self.run_chat('Everyone')
        self.assertEqual(sum(n=='Qwen' for _,n,_ in self.calls),1)
        self.assertNotIn('Kaggle',self.a.targets())

    def test_backup(self):
        self.fail={(5,'Gemini')}
        self.assertEqual(self.run_chat()[0][2],'answer-5-Groq')

    def test_dropout(self):
        self.fail={(1,'Groq')}
        self.assertEqual(len(self.run_chat()),1)
        self.assertEqual(len(self.calls),10)

    def test_refusal(self):
        self.blocked=(2,'Gemini')
        self.assertFalse(self.run_chat())
        self.assertEqual(len(self.calls),7)

    def test_chat(self):
        self.assertFalse(self.run_chat('Everyone'))
        self.assertEqual(len(self.calls),3)


    def test_echo_retry(self):
        copied='One two three four five six seven eight nine ten eleven twelve.'
        better='Test the last valid index because the upper bound may exclude it.'
        with patch('desktop.respond',side_effect=[('m',copied),('m',better)]) as call:
            result=d.critique.review(call,'q','',{'Gemini':copied})
            self.assertEqual(call.call_count,2)
            self.assertIn(better,result[1])
            self.assertNotIn(copied,result[1])

    def test_repeated_copy_skipped(self):
        source='The answer is to repeat the question in full.'
        self.assertEqual(d.critique.review(lambda *_:('m',source),'q','',{'Groq':source})[1],'')

    def test_memory_scope(self):
        self.a.note='Unique personal preference'
        self.a.scope='Qwen only'
        self.run_chat('Everyone')
        self.assertTrue(all(self.a.note not in p for _,_,p in self.calls))
        self.run_chat('Qwen')
        self.assertIn(self.a.note,self.calls[-1][2])
        self.a.new()
        self.calls.clear()
        self.run_chat('Debate')
        self.assertTrue(all(self.a.note not in p for _,_,p in self.calls))
        self.a.scope='All models'
        self.calls.clear()
        self.run_chat('Debate')
        self.assertTrue(all(self.a.note in p for _,_,p in self.calls))
        self.assertNotIn(self.a.note,self.a.path.read_text(encoding='utf8'))

    def test_search_and_memory_layout(self):
        self.run_chat('Everyone')
        self.a.search.set('sample')
        self.assertEqual(len(self.a.files),1)
        self.a.search.set('unrelated')
        self.assertEqual(len(self.a.files),0)
        self.a.memory_panel()
        self.root.update_idletasks()
        self.assertTrue(self.a.root.winfo_children()[-1].winfo_exists())

class MemoryTests(unittest.TestCase):
    def test_encrypted_settings(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(d.vault,'path',Path(folder)/'settings'):
            v=d.vault
            v.save({'Gemini':'dummy-key'},{'Gemini'})
            self.assertEqual(v.memory(),('','All models'))
            v.remember('Use metric units','Qwen only')
            self.assertNotIn(b'Use metric units',v.path.read_bytes())
            self.assertEqual(v.read(),({'Gemini':'dummy-key'},{'Gemini'}))
            v.save({'Groq':'dummy-key2'},{'Groq'})
            self.assertEqual(v.memory(),('Use metric units','Qwen only'))
            v.forget()
            self.assertEqual(v.read(),({},set()))
            self.assertEqual(v.memory(),('Use metric units','Qwen only'))
            v.remember('','Off')
            self.assertEqual(v.memory(),('','Off'))

    def test_auto_extract(self):
        first=d.extract_notes('Manual','Bro, I prefer short answers. My name is Alex.')
        self.assertIn('short answers',first)
        self.assertIn('Alex',first)
        self.assertEqual(d.extract_notes(first,'i prefer SHORT answers'),first)
        updated=d.extract_notes(first,'Actually, call me Sam.')
        self.assertNotIn('Alex',updated)
        self.assertIn('Manual',updated)
        self.assertIn('Sam',updated)
        for line in ["I prefer tea today.", "My name is Bob?", "I use my password 12345",
                     "I use me@example.org","Don't save this. I like oranges.","I use 555 555 1234"]:
            self.assertEqual(d.extract_notes(updated,line),updated)

    def test_auto_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(d.vault,'path',Path(folder)/'settings'),patch.object(d,'BASE',Path(folder)/'chats'):
            v=d.vault
            v.save({'Groq':'dummy'},{'Groq'})
            root=d.tk.Tk()
            root.withdraw()
            app=d.Squad(root)
            try:
                app.capture_memory("I'm building a study planner.")
                self.assertIn('study planner',v.memory()[0])
                self.assertEqual(app.scope,'All models')
                self.assertIn('study planner',app.memory_text())
                app.select('Qwen')
                self.assertIn('study planner',app.memory_text())
                app.capture_memory('My goal is to learn Spanish.')
                app.undo_memory()
                self.assertNotIn('Spanish',v.memory()[0])
                self.assertEqual(v.read(),({'Groq':'dummy'},{'Groq'}))
            finally: app.close()
            root=d.tk.Tk()
            root.withdraw()
            app=d.Squad(root)
            try:
                self.assertIn('study planner',app.note)
                app.scope='Off'
                app.capture_memory('My name is Ben.')
                self.assertNotIn('Ben',app.note)
            finally: app.close()

class PDFTests(unittest.TestCase):
    @staticmethod
    def fixture(path):
        import sys
        wheel=str(Path(d.__file__).with_name('pypdf-7.4.2-py3-none-any.whl'))
        if wheel not in sys.path: sys.path.insert(0,wheel)
        from pypdf import PdfWriter
        from pypdf.generic import NameObject as N, DictionaryObject as D, DecodedStreamObject
        writer=PdfWriter()
        for line in ('Lecture one. Graphs contain vertices and edges.',
                     'The Willow laboratory uses calibration code MARBLE-728 for Wednesday experiments.',
                     'Lecture three. Binary search requires sorted input.'):
            page=writer.add_blank_page(width=612,height=792)
            font=D({N('/Type'):N('/Font'),N('/Subtype'):N('/Type1'),N('/BaseFont'):N('/Helvetica')})
            page[N('/Resources')]=D({N('/Font'):D({N('/F1'):font})})
            content=DecodedStreamObject()
            content.set_data(f'BT /F1 11 Tf 40 730 Td ({line}) Tj ET'.encode())
            page[N('/Contents')]=writer._add_object(content)
        writer.write(str(path))

    def test_pdf_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'notes.pdf'
            self.fixture(path)
            doc=d.PDFNotes(path)
            self.assertEqual(doc.search('calibration code')[0][0],2)
            self.assertEqual(doc.search('Summarize page 3')[0][0],3)
            self.assertFalse(doc.search('page 9'))
            self.assertFalse(doc.search('photosynthesis'))
            self.assertEqual(len(list(Path(folder).iterdir())),1)

    def test_fake_source(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'notes.pdf'
            self.fixture(path)
            doc=d.PDFNotes(path)
            local=Mock()
            local.chat.return_value='{"answer":"unverified","sources":[999]}'
            answer,sources=doc.answer(local,'calibration code')
            self.assertNotIn('unverified',answer)
            self.assertEqual(sources[0][0],2)

class KaggleTests(unittest.TestCase):
    def test_private_host(self):
        for url in ['http://kkb-production.jupyter-proxy.kaggle.net/x','https://kaggle.net.example.org','https://localhost']:
            with self.assertRaises(ValueError): d.providers.Kaggle14B(url)

    def test_pdf_and_chat(self):
        from unittest.mock import Mock
        router=Mock()
        router.kaggle.model='14B'
        router.kaggle.chat.return_value='hello'
        self.assertEqual(d.respond(router,'Kaggle','hi'),('14B','hello'))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'notes.pdf'
            PDFTests.fixture(path)
            router.kaggle.chat.return_value='{"answer":"MARBLE-728","sources":[1]}'
            answer,refs=d.PDFNotes(path).answer(router.kaggle,'calibration code')
            self.assertEqual((answer,refs[0][0]),('MARBLE-728',2))
            router.local.chat.assert_not_called()

    def test_session_url_variants(self):
        base="https://kkb-production.jupyter-proxy.kaggle.net/k/123/abc..d:ef==/proxy"
        for link in (base,base+base,base+"/",base+"?token=sample"):
            self.assertEqual(d.providers.Kaggle14B(link).base,"/k/123/abc..d:ef==/proxy")
        for link in (base+"/../x",base+"/%2E%2E/x",base+"?token=%0A",base+" https://example.com"):
            with self.assertRaises(ValueError): d.providers.Kaggle14B(link)
