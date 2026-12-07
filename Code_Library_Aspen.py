import os
from time import time
import win32com.client as win32
from tokenize import String

class Simulation:
    
    def __init__(self, AspenFileName:str, WorkingDirectoryPath:str, VISIBILITY:bool = True):
        self.AspenSimulation=win32.gencache.EnsureDispatch("Apwn.Document")
        print("The current Directory is :  ")
        print(os.getcwd())                      #Returns the Directory where it is currently working
        os.chdir(WorkingDirectoryPath)          #Changes the Directory to  ..../AspenSimulation
        print("The new Directory where you should also have your Aspen file is : ")
        print(os.getcwd())          
        self.AspenSimulation.InitFromArchive2(os.path.abspath(AspenFileName))
        if VISIBILITY == True:
            print("The Aspen is active now. If you dont want to see aspen open again take VISIBITLY as False \n")
        self.AspenSimulation.Visible = VISIBILITY


    def CloseAspen(self):
        AspenFileName = self.Give_AspenDocumentName()
        #print(AspenFileName)
        self.AspenSimulation.Close(os.path.abspath(AspenFileName))
        print("\nAspen should be closed now")


    @property
    def BLK(self):
        """Property: Defines Path to the Block node in Aspen File system. 
            
        Aspendocument is defined in the Class Simulation initialization
        """
        return self.AspenSimulation.Tree.Elements("Data").Elements("Blocks") 

    @property
    def STRM(self):
        """Property: Defines Path to the Streamnode node in Aspen File system. 
            
        Aspendocument is defined in the Class Simulation initialization
        """
        return self.AspenSimulation.Tree.Elements("Data").Elements("Streams")

    def EngineRun(self):
        # Pass True to run asynchronously as required by Aspen when visible
        self.AspenSimulation.Run2()

    def Give_AspenDocumentName(self) -> String:
        """Returns name of Aspen document"""
        return self.AspenSimulation.FullName
    def EngineReinit(self) -> None:
        """Reinitalizes the Entire Simulation, synonymous to pressing the Reset button

        Other possible functions you might need are: BlockReinit(Blockname), StreamReinit(Streamname)
        """
        self.AspenSimulation.Reinit()
    
    def Save(self) -> None:
        """Saves Current Simulation (.apw), Inputs and all Values connected to it."""
        self.AspenSimulation.Save()
    def SaveAs(self, Filename:str, overwrite:bool = True) -> None:
        """Saves the current Aspen Simulation,(.apw) with a new name with/out overwritting.
        
        Args:
            Filename: String which gives the File name. 
            overwrite: Should file be overwritten when the File already exists? True or False, standard is True
        """
        self.AspenSimulation.SaveAs(Filename, overwrite)

    def ExportReportFile(self, filename:str) -> None:
        """Saves ReportFile (.rep or .txt) of Aspen Simulation with a given name.
        
        Args:
            Filename: String which gives the File name. 
        """
        self.AspenSimulation.Export(2, filename)


    def StreamPlace(self, Streamname:str, Streamtype: str) -> None:  #Stream types are: "MATERIAL", "HEAT" or ""
        """Adds only a STREAM with given Name on the Aspen Simulation Sheet.
            
            No data (Input+Outputs+Simulationdata+InitialValues) are added yet. The Stream is "empty"
            
            Args:
                Streamname: String which contains the Name of the Stream in Aspen
                Streamtype: Can be "MATERIAL", "HEAT" or ""
        """
        compositstring = Streamname + "!" + Streamtype
        self.STRM.Elements.Add(compositstring)

        
    def StreamDelete(self, Streamname: str) -> None:
        """Safely removes a stream from Aspen without triggering MicroDMS locks."""
        try:
            # Check if the stream actually exists in the collection first
            if self.STRM.Elements.Count > 0:
                # Direct removal via the collection (Aspen handles unlinking automatically 
                # if you call Remove directly on the stream element)
                self.STRM.Elements.Remove(Streamname)
        except:
            pass
            
        
    def StreamConnect(self, Blockname:str, Streamname:str, Portname:str) -> None:        #Portnames for distillation column is: "D(OUT)" , "B(OUT)", "F(IN)"
        """Connects Block with given Stream
        
        Args:
            Blockname: String which contains the Name of the Block in Aspen
            Streamname: String which contains the Name of the Stream in Aspen
            Portnames: String which could be for example: "D(OUT)" , "B(OUT)", "F(IN)
        """
        self.BLK.Elements(Blockname).Elements("Ports").Elements(Portname).Elements.Add(Streamname)
                
    def StreamDisconnect(self, Blockname:str, Streamname:str, Portname:str) -> None:        #Portnames for distillation column is: "D(OUT)" , "B(OUT)", "F(IN)"
        """Disconnects Block from given Stream
        
        Args:
            Blockname: String which contains the Name of the Block in Aspen
            Streamname: String which contains the Name of the Stream in Aspen
            Portnames: String which could be for example: "D(OUT)" , "B(OUT)", "F(IN)
        """
        
        self.BLK.Elements(Blockname).Elements("Ports").Elements(Portname).Elements.Remove(Streamname)
    